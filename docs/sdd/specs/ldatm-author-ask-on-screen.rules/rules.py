"""Run-time rules of the Author walk (ldatm-author-ask-on-screen), as one executable model.

This file is the source of truth for the walk's run-time rules: what each call may do, in what order
refusals are checked, what sets and clears each latch, which cause an ask's decision gets, and what
each answer does. The spec's tables are generated from it (tables.py), and explore.py searches it
for dead ends. Nothing here talks to a device: screens are abstract.

Owner answers it rests on (spec section 9): CQ-AS1 (own and arrival words), CQ-AS2 (ask on the screen),
CQ-AS6/CQ-AS14 (one probe, evidence only), CQ-AS7 (greedy order), CQ-AS10/CQ-AS13 (don't-tap words
refused by code), CQ-AS15 (confidence below 0.6 asks), CQ-AS16 (steps to reproduce, no click on the
picture), CQ-AS20 (a note retries once), CQ-AS24 (memory tried first), CQ-AS29 (every candidate, cap 5),
CQ-AS30 (a rejected lock ends the run).
"""
from __future__ import annotations

CONFIDENCE_MIN = 0.6
TRIAL_CAP = 5

# ---------------------------------------------------------------------------------------------
# Abstract test
#
# test = {
#   'name': str, 'start': screen,
#   'screens': {screen: [(row_id, frozenset(words), tappable), ...]},   # row order = screen order
#   'alerts': {screen: (alert_name, n_actions)}       # an alert the test does not name, shown on arrival
#   'taps': {(screen, row_id): screen},                # missing: the tap stays on the screen
#   'back': {screen: screen},                          # where a return tap lands; missing: stays
#   'steps': [{'n': 1, 'own': [...], 'arrival': [...], 'dont': [...], 'conflict': [...], 'expect': 'leave'|'stay'}],
#   'expected': [...],                                 # the Expected block: arrival words of step 'E'
#   'right': {(n, word): row_id},                      # which row the test means (the person knows it)
#   'memory': {(n, word): ('locked'|'rejected', row_id)},
#   'rebuild_ok': bool,                                # False: a rebuild cannot run (CQ-AS72 cases)
# }
# ---------------------------------------------------------------------------------------------


def step(test, n):
    for s in test['steps']:
        if s['n'] == n:
            return s
    return None


def last_n(test):
    return max(s['n'] for s in test['steps'])


def arrival_words(test, n):
    """CQ-AS1. The last numbered step's arrival words include the Expected block's, keyed 'E'."""
    out = [(n, w) for w in step(test, n).get('arrival', [])]
    if n == last_n(test):
        out += [('E', w) for w in test.get('expected', [])]
    return out


def own_words(test, n):
    s = step(test, n)
    return [(n, w) for w in s.get('own', []) if w not in s.get('dont', [])]


def named_words(test):
    out = []
    for s in test['steps']:
        out += own_words(test, s['n'])
        out += [(s['n'], w) for w in s.get('arrival', [])]
    out += [('E', w) for w in test.get('expected', [])]
    return out


def is_conflicting(test, key):
    n, w = key
    return n != 'E' and w in step(test, n).get('conflict', [])


def rows(test, scr):
    return test['screens'][scr]


def avoided(test, scr, n, rid):
    if n == 'E':
        return False
    dont = step(test, n).get('dont', [])
    for r, words, _ in rows(test, scr):
        if r == rid:
            return any(d in words for d in dont)
    return False


def candidates(test, scr, key):
    n, w = key
    return [r for r, words, _ in rows(test, scr) if w in words and not avoided(test, scr, n, r)]


def tappable(test, scr, rid):
    return any(r == rid and t for r, _, t in rows(test, scr))


def on_screen(test, scr, rid):
    return any(r == rid for r, _, _ in rows(test, scr))


def tap(test, scr, rid):
    return test['taps'].get((scr, rid), scr)


# ---------------------------------------------------------------------------------------------
# State. A plain dict; key() freezes it for the search.
# ---------------------------------------------------------------------------------------------

def initial(test):
    return {
        'screen': test['start'],   # where the device is
        'seen': None,              # the screen of the latest observe; None: no observe since the last act
        'alert': None,             # an alert the test does not name, on the latest observe
        'acts': (),                # committed acts: (kind, n, row, from_screen, to_screen, is_detour)
        'judge': None,             # LATCH judge_pending: (kind, key, row, from_screen, act_index, person)
        'act_settled': frozenset(),   # own words the open act settled; a failed step act gives them back
        'locks': {},               # (n, w) -> (source, row)
        'failed': {},              # (n, w) -> frozenset of rows that failed a trial
        'settled': frozenset(),    # (n, w) with exactly one candidate where the run used or saw it
        'arrival_pending': frozenset(),   # LATCH
        'arrival_seen': {},        # n -> the step's arrival screen
        'probes': {},              # (n, w) -> probes taken
        'extra': {},               # (n, w) -> one more probe or trial granted by a note answer
        'due': {},                 # LATCH ask_due: (n, w) or 'device' -> cause
        'late': frozenset(),       # words made due by an uncertain_step refusal at finalize
        'notes': frozenset(),      # words whose one note answer is used
        'low': frozenset(),        # words refused for a low score
        'answer_failed': frozenset(),
        'off_path': None,          # LATCH off_path: (start_screen, return_tap_taken, detour_word)
        'r2': 0, 'answered': 0, 'tapped_avoided': False,
        'end': None,               # sealed | rejected | stopped | device_lost
        'paused': None,            # an open ask: (tuple of keys, cited screen)
        'log': (),                 # refusal causes seen (for the reachability report only)
    }


def key(st):
    def fz(v):
        if isinstance(v, dict):
            return tuple(sorted((repr(k), fz(x)) for k, x in v.items()))
        if isinstance(v, (set, frozenset)):
            return tuple(sorted(repr(x) for x in v))
        if isinstance(v, (list, tuple)):
            return tuple(fz(x) for x in v)
        return v
    return fz({k: v for k, v in st.items() if k != 'log'})


def clone(st):
    out = dict(st)
    for k in ('locks', 'failed', 'arrival_seen', 'probes', 'extra', 'due'):
        out[k] = dict(st[k])
    return out


# ---------------------------------------------------------------------------------------------
# Calls the agent can make. A call is a dict:
#   {'call': 'observe'}
#   {'call': 'act', 'n': step, 'row': id, 'conf': 'hi'|'lo'}      a step's act (prose_ref n)
#   {'call': 'probe', 'key': (n, w), 'row': id, 'conf': ...}       probe_for an arrival word
#   {'call': 'return'}                                              helper: return
#   {'call': 'dismiss'}                                             helper: dismiss (one-action alert)
#   {'call': 'ask', 'keys': (...)}                                  decision-form ask
#   {'call': 'finalize'}                                            stamp and finalize together
# ---------------------------------------------------------------------------------------------

def trial_key(test, st, call):
    """Section 2, Trial: a step's act on a tappable candidate of an unsettled own word of its step
    that holds no lock, or the first act on a person lock's row. Returns the word or None."""
    if call['call'] != 'act' or st['seen'] is None:
        return None
    n, r, scr = call['n'], call['row'], st['seen']
    for k in own_words(test, n):
        lk = st['locks'].get(k)
        if lk and lk[0] == 'person' and lk[1] == r and not lk[2:]:
            return k
    for k in own_words(test, n):
        if k in st['locks'] or k in st['settled']:
            continue
        c = candidates(test, scr, k)
        if r in c and (len(c) != 1 or is_conflicting(test, k)):
            return k
    return None


def person_row(st, k, r):
    lk = st['locks'].get(k)
    return bool(lk and lk[0] == 'person' and lk[1] == r)


def current_n(test, st):
    done = [a[1] for a in st['acts'] if a[0] == 'act' and not a[5]]
    return max(done) if done else 1


# Each guard: (cause, applies_to, holds(test, st, call) -> word or True or None, sets_ask_due_cause, next, text)
# The first that holds gives the one refusal (AC-AS1.6 order). The text column is the spec's words.

def g_stale(test, st, c):
    return st['seen'] is None or None


def g_judge(test, st, c):
    if st['judge'] is None:
        return None
    return c['call'] in ('act', 'probe') or None


def g_off_path(test, st, c):
    if st['off_path'] is None or st['due'].get('device'):
        return None
    return c['call'] in ('act', 'probe') or None


def g_return_limit(test, st, c):
    if c['call'] != 'return':
        return None
    op = st['off_path']
    return (op is None or op[1] or bool(st['due'].get('device'))) or None


def g_dont_tap(test, st, c):
    if c['call'] in ('return', 'dismiss'):
        # a helper act is checked against the walk's current step (CQ-AS13)
        r = test.get('back_row' if c['call'] == 'return' else 'dismiss_row', {}).get(st['seen'])
        return (r is not None and avoided(test, st['seen'], current_n(test, st), r)) or None
    if c['call'] in ('act', 'probe'):
        n = c['n'] if c['call'] == 'act' else c['key'][0]
        n = current_n(test, st) if n == 'E' else n
        return avoided(test, st['seen'], n, c['row']) or None
    return None


def g_device(test, st, c):
    return (c['call'] in ('act', 'probe') and bool(st['due'].get('device'))) or None


def g_due(test, st, c):
    if c['call'] not in ('act', 'probe') or not st['due']:
        return None
    return True


def g_conflict(test, st, c):
    if c['call'] != 'act':
        return None
    for k in own_words(test, c['n']):
        if is_conflicting(test, k) and not person_row(st, k, c['row']) and c['row'] in candidates(test, st['seen'], k):
            if k not in st['locks']:
                return k
    return None


def g_low(test, st, c):
    if c.get('conf') != 'lo':
        return None
    if c['call'] == 'probe':
        return c['key'] if c['key'] in st['arrival_pending'] else None
    k = trial_key(test, st, c)
    if k and not person_row(st, k, c['row']):
        return k
    return None


def g_cap(test, st, c):
    k = trial_key(test, st, c)
    if k is None or person_row(st, k, c['row']):
        return None
    return k if len(st['failed'].get(k, ())) >= TRIAL_CAP + st['extra'].get(k, 0) else None


def g_probe_not_pending(test, st, c):
    return (c['call'] == 'probe' and c['key'] not in st['arrival_pending']) or None


def g_probe_limit(test, st, c):
    if c['call'] != 'probe':
        return None
    k = c['key']
    return k if st['probes'].get(k, 0) >= 1 + st['extra'].get(k, 0) else None


def g_probe_repeat(test, st, c):
    if c['call'] != 'probe':
        return None
    return c['key'] if c['row'] in st.get('probe_rows', {}).get(c['key'], ()) else None


def g_arrival(test, st, c):
    if not st['arrival_pending']:
        return None
    if c['call'] == 'finalize':
        return True
    if c['call'] == 'act':
        pend = {k[0] for k in st['arrival_pending']}
        pend = {last_n(test) if p == 'E' else p for p in pend}
        return (c['n'] > min(pend)) or None
    return None


def g_step_done(test, st, c):
    """An act names a step whose own words are all covered, and its row is a candidate of an uncovered
    own word of a later step: the act belongs to that later step."""
    if c['call'] != 'act':
        return None
    mine = own_words(test, c['n'])
    if not mine or any(k not in st['locks'] and k not in st['settled'] for k in mine):
        return None
    if any(st['locks'].get(k, ('',))[0] == 'person' and len(st['locks'][k]) == 2 for k in mine):
        return None          # a person's pick not yet acted on: the act carries it out
    for s in test['steps']:
        if s['n'] <= c['n']:
            continue
        for k in own_words(test, s['n']):
            if k not in st['locks'] and k not in st['settled'] and c['row'] in candidates(test, st['seen'], k):
                return k
    return None


def g_word_locked(test, st, c):
    if c['call'] != 'act':
        return None
    for k in own_words(test, c['n']):
        lk = st['locks'].get(k)
        if lk and lk[1] != c['row'] and c['row'] in candidates(test, st['seen'], k) and on_screen(test, st['seen'], lk[1]):
            return k
    return None


def g_repeat(test, st, c):
    k = trial_key(test, st, c)
    if k is None or person_row(st, k, c['row']):
        return None
    return k if c['row'] in st['failed'].get(k, ()) else None


def g_untappable(test, st, c):
    k = trial_key(test, st, c)
    if k is None:
        return None
    return k if not tappable(test, st['seen'], c['row']) else None


def g_memory_first(test, st, c):
    k = trial_key(test, st, c)
    if k is None or person_row(st, k, c['row']) or st['failed'].get(k):
        return None
    m = test.get('memory', {}).get(k)
    if m and m[0] == 'locked' and m[1] != c['row'] and m[1] in candidates(test, st['seen'], k) and \
            tappable(test, st['seen'], m[1]) and m[1] not in st['failed'].get(k, ()):
        return k
    return None


def g_memory_rejected(test, st, c):
    k = trial_key(test, st, c)
    if k is None or person_row(st, k, c['row']):
        return None
    m = test.get('memory', {}).get(k)
    if m and m[0] == 'rejected' and m[1] == c['row']:
        others = [r for r in candidates(test, st['seen'], k) if r != c['row'] and r not in st['failed'].get(k, ()) and tappable(test, st['seen'], r)]
        return k if others else None
    return None


GUARDS = [
    # cause, calls it can refuse, predicate, sets ask_due with this cause, next move, condition (spec words)
    ('stale_observe', 'act, probe, return, dismiss, ask, finalize', g_stale, None, 'observe',
     'No observe line follows the latest act. Every call that acts or asks is chosen from a fresh observe.'),
    ('step_unnamed', 'act, probe', lambda test, st, c: None, None, 'fix_call',
     'The call is malformed: an act names neither a prose step nor a helper role, or both; its prose step is not a row of the word table; a probe names no arrival word; or a prose step\'s act is on a row inside an alert or sheet the test does not name. (An argument check: the model only makes well-formed calls.)'),
    ('judge_pending', 'act, probe', g_judge, None, 'observe',
     'A trial or probe is not judged yet, because the observe after it showed an alert the test does not name.'),
    ('off_path', 'act, probe', g_off_path, None, 'return_or_observe',
     'A detour is open: a failed trial, a failed step act or a probe left the screen it started from, or the person called a tap wrong.'),
    ('return_limit', 'return', g_return_limit, None, 'observe',
     'No detour is open, its one return tap is already taken, or the device is lost.'),
    ('dont_tap', 'act, probe, return, dismiss', g_dont_tap, None, 'other_row',
     'The row is an avoided row: it matches a word the test says not to tap in the act\'s step (for a helper act, the walk\'s current step). A refused dismissal\'s next move is always an ask on the signed form, where the person answers the alert.'),
    ('device_off_path', 'act, probe', g_device, None, 'ask',
     'A detour\'s return check and its rebuild both failed: the device is lost.'),
    ('ask_first', 'act, probe', g_due, None, 'ask',
     '`ask_due` is set for a word.'),
    ('conflicting', 'act', g_conflict, 'conflicting', 'ask',
     'The row is a candidate of a conflicting word of the step, and no person lock covers it.'),
    ('low_confidence', 'act, probe', g_low, 'low_confidence', 'ask',
     'A trial\'s confidence, or a probe\'s for a word with `arrival_pending`, is below CONFIDENCE_MIN.'),
    ('trial_cap', 'act', g_cap, 'trial_cap', 'ask',
     'The word already holds TRIAL_CAP failed trials (plus one after a note answer).'),
    ('probe_not_pending', 'probe', g_probe_not_pending, None, 'go_on',
     'The probed word has no `arrival_pending` entry.'),
    ('probe_limit', 'probe', g_probe_limit, 'probe_failed', 'ask',
     'The word already had its one probe (plus one after a note answer).'),
    ('probe_repeat', 'probe', g_probe_repeat, None, 'other_row',
     'This row was already probed for this word.'),
    ('arrival_pending', 'act, finalize', g_arrival, None, 'probe_or_ask',
     'An arrival word of an earlier step is pending, and this act names a later step, or this is finalize.'),
    ('step_done', 'act', g_step_done, None, 'later_step',
     'Every own word of the act\'s step is covered, and the row is a candidate of an uncovered own word of a later step.'),
    ('word_locked', 'act', g_word_locked, None, 'locked_row',
     'The word is locked to another row, and that row is on this screen.'),
    ('trial_repeat', 'act', g_repeat, None, 'other_row',
     'This candidate already failed a trial for this word.'),
    ('untappable', 'act', g_untappable, None, 'other_row',
     'The candidate has no unique rung, so it is never a trial target.'),
    ('memory_first', 'act', g_memory_first, None, 'other_row',
     'The locator memory holds a lock for this word, its row is a tappable candidate here and untried, and this is another row.'),
    ('memory_rejected', 'act', g_memory_rejected, None, 'other_row',
     'A reviewer rejected this row for this word before, and another untried tappable candidate exists.'),
    ('stay_unchecked', 'act', lambda test, st, c: None, None, 'fix_call',
     'A trial declares `expect: stay`, its gesture is not a tap, and it declares no check. (An argument check: the model only makes well-formed calls.)'),
]


def next_move(st, nxt):
    """AC-AS1.6: a refusal's next move. Whatever the cause, an unjudged act is judged first, then an
    open detour is closed first, then a due word is asked. Only then does the cause's own move apply."""
    if st['seen'] is None or st['judge'] is not None:
        return 'observe'
    if st['off_path'] is not None and not st['due'].get('device'):
        return 'return_or_observe'
    if st['due'] and nxt not in ('ask',):
        return 'ask'
    return nxt


def refusal(test, st, c):
    for cause, applies, pred, sets, nxt, _ in GUARDS:
        if c['call'] not in [a.strip() for a in applies.split(',')]:
            continue
        hit = pred(test, st, c)
        if hit:
            if cause == 'dont_tap' and c['call'] == 'dismiss':
                return cause, hit, sets, 'alert_ask'   # the person answers the alert, whatever else is open
            return cause, hit, sets, next_move(st, nxt)
    return None


# ---------------------------------------------------------------------------------------------
# Latches: what sets each, what clears it, what it refuses. Generated into the spec.
# ---------------------------------------------------------------------------------------------

LATCHES = [
    ('judge_pending',
     'a trial or probe whose next observe shows an alert the test does not name',
     'the first later observe with no such alert: it judges the act',
     'acts and probes (`judge_pending`); not a dismiss, an ask on the signed form, an observe or finalize'),
    ('off_path',
     'a judging observe on which a failed trial, a failed step act or a probe left the screen it started from; an answer that calls a leave lock wrong',
     'an observe whose return check passes; a rebuild whose check passes; a person\'s "back" answer whose resume check passes',
     'acts and probes (`off_path`); an ask is refused `return_first`'),
    ('arrival_pending',
     'an arrival observe on which an arrival word of the step has no candidate and no lock',
     'a later arrival observe of the step with exactly one candidate (settled) or several (a `shown` lock); a probe lock; an answer',
     'an act of a later step and finalize (`arrival_pending`)'),
    ('ask_due',
     'a refusal whose cause sets it (Table R1); a judging observe on which every tappable candidate of the word has failed, or a person-picked row failed; a failed probe when the word has no probe left; a conflicting arrival word that its arrival observe or a probe shows; a lost device (key `device`). An `uncertain_step` refusal at finalize sets nothing: its record names the open words, and the agent may ask about them',
     'only an answer',
     'every act and probe (`ask_first`, or `device_off_path` for the device)'),
]


# ---------------------------------------------------------------------------------------------
# Effects
# ---------------------------------------------------------------------------------------------

def set_due(st, k, cause):
    if k not in st['due']:
        st['due'][k] = cause


def apply_refusal(test, st, c, ref):
    cause, hit, sets, nxt = ref
    s2 = clone(st)
    s2['log'] = st['log'] + (cause,)
    if sets and isinstance(hit, tuple):
        if cause == 'low_confidence':
            s2['low'] = st['low'] | {hit}
        set_due(s2, hit, sets)
    return s2


def detour_word(test, st, k):
    return k


def do_act(test, st, c):
    """An act that passed every guard. The gesture is performed; the device moves."""
    s2 = clone(st)
    scr = st['seen']
    if c['call'] == 'act':
        r = c['row']
        k = trial_key(test, st, c)
        to = tap(test, scr, r)
        s2['screen'] = to
        s2['seen'] = None
        idx = len(st['acts'])
        s2['acts'] = st['acts'] + (('act', c['n'], r, scr, to, False),)
        # C2: every own word of the act's step with exactly one candidate on the act's observe is settled
        for kk in own_words(test, c['n']):
            if kk != k and kk not in st['locks'] and len(candidates(test, scr, kk)) == 1 and not is_conflicting(test, kk):
                s2['settled'] = s2['settled'] | {kk}
        if k:
            s2['judge'] = ('trial', k, r, scr, idx, person_row(st, k, r))
        else:
            if step(test, c['n'])['expect'] == 'leave' and to != scr:
                s2['judge'] = ('step', None, r, scr, idx, False)
            elif step(test, c['n'])['expect'] == 'stay' and not on_screen(test, to, r):
                # Section 2, Failed step act: the settle outcome is `departed`, so the tapped row is gone
                s2['judge'] = ('left', None, r, scr, idx, False)
                s2['act_settled'] = s2['settled'] - st['settled']
        return s2
    if c['call'] == 'probe':
        k, r = c['key'], c['row']
        to = tap(test, scr, r)
        s2['screen'] = to
        s2['seen'] = None
        idx = len(st['acts'])
        s2['acts'] = st['acts'] + (('probe', k[0], r, scr, to, True),)
        s2['probes'][k] = st['probes'].get(k, 0) + 1
        s2['probe_rows'] = dict(st.get('probe_rows', {}))
        s2['probe_rows'][k] = st.get('probe_rows', {}).get(k, frozenset()) | {r}
        s2['judge'] = ('probe', k, r, scr, idx, False)
        s2['r2'] = 1
        return s2
    if c['call'] == 'return':
        op = st['off_path']
        to = test['back'].get(scr, scr)
        s2['screen'] = to
        s2['seen'] = None
        s2['acts'] = st['acts'] + (('return', None, None, scr, to, True),)
        s2['off_path'] = (op[0], True, op[2])
        return s2
    if c['call'] in ('dismiss', 'alert_answer'):
        under = test['alerts'][scr][1]
        s2['screen'] = under
        s2['alert'] = None
        s2['seen'] = None
        inside = st['off_path'] is not None or (st['judge'] is not None and st['judge'][0] in ('probe', 'left'))
        s2['acts'] = st['acts'] + ((c['call'], None, None, scr, under, inside),)
        s2['r2'] = 1
        return s2
    raise ValueError(c)


def replay_screen(test, st):
    """Rebuild: reset the app, then replay every committed step's act that is not a detour."""
    scr = test['start']
    for kind, n, r, frm, to, detour in st['acts']:
        if kind != 'act' or detour:
            continue
        if not on_screen(test, scr, r):
            return None
        scr = tap(test, scr, r)
    return scr


def mark_detour(st, idx):
    a = list(st['acts'])
    k, n, r, frm, to, _ = a[idx]
    a[idx] = (k, n, r, frm, to, True)
    st['acts'] = tuple(a)


def evaluate_arrival(test, s2, n, scr):
    """Section 2, Arrival observe; AC-AS1.2, AC-AS1.7. Checks every arrival word of step n that no lock
    covers and that is not settled."""
    s2['arrival_seen'][n] = scr
    for k in arrival_words(test, n):
        if k in s2['locks'] or k in s2['settled'] or k in s2['due']:
            continue
        c = candidates(test, scr, k)
        if is_conflicting(test, k):
            if c:
                set_due(s2, k, 'conflicting')
                s2['arrival_pending'] = s2['arrival_pending'] - {k}
            else:
                s2['arrival_pending'] = s2['arrival_pending'] | {k}
            continue
        if len(c) == 1:
            s2['settled'] = s2['settled'] | {k}
            s2['arrival_pending'] = s2['arrival_pending'] - {k}
        elif len(c) > 1:
            s2['locks'][k] = ('shown', tuple(c))
            s2['arrival_pending'] = s2['arrival_pending'] - {k}
        else:
            s2['arrival_pending'] = s2['arrival_pending'] | {k}


def all_failed(test, st, k, scr):
    tap_c = [r for r in candidates(test, scr, k) if tappable(test, scr, r)]
    return bool(tap_c) and all(r in st['failed'].get(k, ()) for r in tap_c)


def observe(test, st, outcome=None):
    """One observe call: one line. Judges a pending act, runs the return check or the rebuild, and
    checks arrival words. `outcome` picks the device's nondeterministic result for a rebuild."""
    s2 = clone(st)
    scr = st['screen']
    s2['seen'] = scr
    alert = test.get('alerts', {}).get(scr)
    if alert:
        s2['alert'] = alert            # trial_result / probe_result: alert. No judgment, no arrival check.
        return s2
    s2['alert'] = None
    j = st['judge']
    if j:
        s2['judge'] = None
        kind, k, r, frm, idx, person = j
        changed = scr != frm
        if kind == 'trial':
            declared = step(test, k[0])['expect']
            worked = changed if declared == 'leave' else (not changed)
            if worked:
                s2['locks'][k] = ('person', r, 'acted') if person else ('trial', r)
                if declared == 'leave':
                    s2['last_leave'] = dict(st.get('last_leave', {}))
                    s2['last_leave'][k[0]] = (idx, k, frm)
                    evaluate_arrival(test, s2, k[0], scr)
            else:
                s2['failed'][k] = st['failed'].get(k, frozenset()) | {r}
                mark_detour(s2, idx)
                if person:
                    del s2['locks'][k]
                    s2['answer_failed'] = s2['answer_failed'] | {k}
                    set_due(s2, k, 'answer_failed')
                elif all_failed(test, s2, k, frm):
                    set_due(s2, k, 'all_failed')
                if changed:
                    s2['off_path'] = (frm, False, k)
                    return return_check(test, s2, scr, first=True)
        elif kind == 'probe':
            c = candidates(test, scr, k)
            if len(c) == 1 and not is_conflicting(test, k):
                # one probe counts for every pending entry of the same word (the last step and E)
                for kk in [x for x in s2['arrival_pending'] if x[1] == k[1]] or [k]:
                    if kk not in s2['due']:
                        s2['locks'][kk] = ('probe', c[0])
                        s2['arrival_pending'] = s2['arrival_pending'] - {kk}
            elif len(c) >= 1 and is_conflicting(test, k):
                set_due(s2, k, 'conflicting')
                s2['arrival_pending'] = s2['arrival_pending'] - {k}
                s2['cite'] = dict(st.get('cite', {}), **{repr(k): scr})   # the ask shows the probe's screen
            elif s2['probes'].get(k, 0) >= 1 + s2['extra'].get(k, 0):
                set_due(s2, k, 'probe_failed')     # a failed probe asks only when the word has no probe left
            if changed:
                s2['off_path'] = (frm, False, k)
                return return_check(test, s2, scr, first=True)
        elif kind == 'left':
            # AC-AS2.15: the failed step act is a detour, and its own words wait for an act that works
            n = st['acts'][idx][1]
            mark_detour(s2, idx)
            s2['settled'] = s2['settled'] - st['act_settled']
            s2['act_settled'] = frozenset()
            if changed:
                s2['off_path'] = (frm, False, (n, 'step %d' % n))
                return return_check(test, s2, scr, first=True)
        elif kind == 'step':
            evaluate_arrival(test, s2, st['acts'][idx][1], scr)
        return s2
    if st['off_path']:
        return return_check(test, s2, scr, first=False, outcome=outcome)
    return s2


def return_check(test, s2, scr, first, outcome=None):
    """Section 2, Return check. The step's screen is back when the observe shows the screen the detour
    started from. The judging observe itself never rebuilds: the agent first gets its one return tap."""
    start, tapped, word = s2['off_path']
    if scr == start:
        s2['off_path'] = None
        s2['return_check'] = 'passed'
        return s2
    if first:
        return s2
    if not tapped and not s2.get('waited'):
        pass
    # second chance gone: rebuild inside this observe call
    to = replay_screen(test, s2) if test.get('rebuild_ok', True) else None
    if outcome == 'rebuild_fails':
        to = None
    if to is not None and to == start:
        s2['screen'] = to
        s2['seen'] = to
        s2['off_path'] = None
        return s2
    set_due(s2, 'device', 'device_off_path')
    return s2


def evaluate_finalize(test, st):
    """Covered: a lock, a settled word, or a person answer. Returns the words that are not covered."""
    out = []
    ln = last_n(test)
    stay_end = step(test, ln)['expect'] == 'stay' and any(a[0] == 'act' and a[1] == ln for a in st['acts'])
    for k in named_words(test):
        if k in st['locks'] or k in st['settled']:
            continue
        if stay_end and k in arrival_words(test, ln) and st['seen'] is not None and \
                len(candidates(test, st['seen'], k)) == 1 and not is_conflicting(test, k) and k not in st['due']:
            continue               # C2 on finalize's observe: one visible row
        out.append(k)
    return out


# ---------------------------------------------------------------------------------------------
# Asks
# ---------------------------------------------------------------------------------------------

CAUSES = [
    # cause, condition, trigger, answers offered
    ('device_off_path', 'a detour\'s return and its rebuild failed', 'T5', 'back, stop'),
    ('conflicting', 'the word is a conflicting word', 'T5', 'pick, typed, stop'),
    ('answer_failed', 'the act on a person\'s pick did not work', 'T5', 'pick, typed, stop'),
    ('trial_cap', 'a trial was refused `trial_cap`', 'T5', 'pick, typed, note, stop'),
    ('all_failed', 'every tappable candidate failed a trial', 'T5', 'pick, typed, note, stop'),
    ('untappable', 'the word has candidates on the cited observe and none is tappable', 'T5', 'pick, typed, stop'),
    ('probe_failed', 'the arrival word\'s probe failed, or a probe was refused `probe_limit`', 'T1', 'pick, typed, note, wrong_tap, stop'),
    ('low_confidence', 'a trial or probe for the word was refused for a low score', 'T4', 'pick, typed, note, stop'),
    ('no_candidate', 'the word has no candidate on the cited observe', 'T1', 'pick, typed, note, wrong_tap, stop'),
    ('untried', 'a late ask, and the word has a candidate that was not tried', 'T5', 'pick, typed, stop'),
    ('agent_choice', 'no row above holds', 'T4', 'pick, typed, note, stop'),
]

ANSWERS = [
    ('pick', 'a row of the cited observe that is a candidate of the word',
     'a lock with source `person`. For an own word, the next act on that row is judged as a trial; if it fails, the lock is withdrawn, the row barred and `ask_due` set again (`answer_failed`)'),
    ('typed', 'the item\'s exact screen text, matched by code on the cited observe',
     'as `pick` for the one row it matches; with no match or several, the form says so and stays open (the model treats it as `pick`)'),
    ('note', 'once per word, not for `conflicting`, `answer_failed`, `untappable`, `untried` or a device ask',
     'clears `ask_due` and the low-score mark; an own word whose every candidate failed may have each candidate tried once more, and its cap rises by one; an arrival word gets one more probe'),
    ('wrong_tap', 'a decision for an arrival word whose step\'s last `leave` act holds a lock with source `trial`',
     'the lock becomes a failed trial (row barred, counts toward TRIAL_CAP); that act becomes a detour; `off_path` is set from its observe; the step\'s arrival words lose `arrival_pending`; `ask_due` is set for the own word when every tappable candidate has now failed'),
    ('go_on', 'a decision whose word has no `ask_due` (an ask the agent chose to open, or after an `uncertain_step` refusal)',
     'nothing changes for that word; the run goes on'),
    ('back', 'a device ask only', 'the resume check compares the screen with the detour\'s start; passed clears the device `ask_due` and `off_path`'),
    ('stop', 'always', 'ends the run `attempted_and_failed`'),
]


def cause_of(test, st, k, cited, late):
    if k == 'device':
        return 'device_off_path'
    if is_conflicting(test, k):
        return 'conflicting'
    if k in st['answer_failed'] and st['due'].get(k) == 'answer_failed':
        return 'answer_failed'
    d = st['due'].get(k)
    if d in ('trial_cap',):
        return 'trial_cap'
    if d == 'all_failed' or (k[0] != 'E' and all_failed(test, st, k, cited)):
        return 'all_failed'
    c = candidates(test, cited, k)
    if c and not any(tappable(test, cited, r) for r in c):
        return 'untappable'
    if d == 'probe_failed':
        return 'probe_failed'
    if k in st['low']:
        return 'low_confidence'
    if not c:
        return 'no_candidate'
    if late and any(r not in st['failed'].get(k, ()) for r in c):
        return 'untried'
    return 'agent_choice'


def offered(test, st, k, cause, cited):
    out = [] if (k == 'device' or k in st['due']) else [('go_on', None)]
    for a in [x.strip() for x in dict((c[0], c[3]) for c in CAUSES)[cause].split(',')]:
        if a == 'note' and (k in st['notes']):
            continue
        if a in ('pick', 'typed'):
            cited = st.get('cite', {}).get(repr(k), cited)
            own = k[0] != 'E' and k in own_words(test, k[0])
            for r in candidates(test, cited, k):
                if r in st['failed'].get(k, ()) and k[0] != 'E':
                    continue
                if own and not tappable(test, cited, r):
                    continue       # an untappable row of an own word is listed with no choice
                if a == 'pick':
                    out.append(('pick', r))
            continue
        if a == 'wrong_tap':
            ll = st.get('last_leave', {})
            n = last_n(test) if k[0] == 'E' else k[0]
            if n in ll and st['locks'].get(ll[n][1], ('',))[0] == 'trial':
                out.append(('wrong_tap', None))
            continue
        out.append((a, None))
    return out


ASK_REFUSALS = [
    ('stale_observe', 'no observe line follows the latest act', 'observe'),
    ('judge_first', 'a trial or probe is not judged yet', 'observe'),
    ('return_first', 'a detour is open and the device is not lost', 'return_or_observe'),
]


def g_ask(test, st, c):
    """Refusals of an ask call."""
    if st['seen'] is None:
        return 'stale_observe'
    if st['judge'] is not None:
        return 'judge_first'
    if st['off_path'] is not None and not st['due'].get('device'):
        return 'return_first'
    return None


def open_ask(test, st, keys, late=False):
    s2 = clone(st)
    s2['paused'] = (tuple(keys), st['seen'], late)
    return s2


def answer(test, st, choice):
    """choice: tuple of (key, (answer, row)) for every decision of the open ask."""
    keys, cited, late = st['paused']
    s2 = clone(st)
    s2['paused'] = None
    s2['answered'] = 1
    for k, (a, r) in choice:
        if a == 'stop':
            s2['end'] = 'stopped'
            return s2
    for k, (a, r) in choice:
        if a == 'back':
            s2['due'].pop(k, None)
            s2['screen'] = s2['off_path'][0] if s2['off_path'] else s2['screen']
            s2['off_path'] = None
            s2['seen'] = None
    for k, (a, r) in choice:
        if a == 'wrong_tap':
            n = last_n(test) if k[0] == 'E' else k[0]
            idx, ok, frm = st['last_leave'][n]
            if s2['locks'].get(ok, ('',))[0] != 'trial':
                continue
            lr = s2['locks'][ok][1]
            del s2['locks'][ok]
            s2['failed'][ok] = s2['failed'].get(ok, frozenset()) | {lr}
            mark_detour(s2, idx)
            pr = dict(s2.get('probe_rows', {}))
            for ak in arrival_words(test, n):
                s2['arrival_pending'] = s2['arrival_pending'] - {ak}
                s2['due'].pop(ak, None)
                if s2['locks'].get(ak, ('',))[0] in ('shown', 'probe'):
                    del s2['locks'][ak]
                s2['settled'] = s2['settled'] - {ak}
                s2['probes'].pop(ak, None)          # the next arrival screen is a new screen
                s2['extra'].pop(ak, None)
                s2['notes'] = s2['notes'] - {ak}     # and the person may guide it again
                pr.pop(ak, None)
            s2['probe_rows'] = pr
            s2['off_path'] = (frm, False, ok)
            if all_failed(test, s2, ok, frm):
                set_due(s2, ok, 'all_failed')
            s2['seen'] = None
    for k, (a, r) in choice:
        if a in ('back', 'wrong_tap'):
            continue
        s2['due'].pop(k, None)
        if repr(k) in s2.get('cite', {}):
            s2['cite'] = {x: y for x, y in s2['cite'].items() if x != repr(k)}
        if a == 'pick':
            s2['locks'][k] = ('person', r)
            s2['arrival_pending'] = s2['arrival_pending'] - {k}
            s2['answer_failed'] = s2['answer_failed'] - {k}
        elif a == 'note':
            s2['notes'] = s2['notes'] | {k}
            s2['extra'][k] = s2['extra'].get(k, 0) + 1
            s2['low'] = s2['low'] - {k}
            if k[0] != 'E' and k in s2['failed'] and all_failed(test, s2, k, cited):
                s2['failed'][k] = frozenset()      # the note lets the agent try each row once more
        elif a == 'go_on':
            pass
    s2['late'] = frozenset()
    return s2


def deviations(test, st, left):
    """AC-AS8.12 (ADR 0025): each word nothing covers, with the element the last kept act of its step tapped,
    or None when no kept act names the step. An expected word never takes the step's tap."""
    out = []
    for k in left:
        own = k[0] != 'E' and k in own_words(test, k[0])
        rows = [a[2] for a in st['acts'] if a[0] == 'act' and not a[5] and a[1] == k[0]] if own else []
        out.append((k, rows[-1] if rows else None))
    return tuple(out)


def finalize(test, st):
    """stamp and finalize. Returns ('review', deviations) or ('review', None) or ('sealed', None).
    A word nothing covers is a deviation for the review, never a refusal (AC-AS8.12)."""
    left = evaluate_finalize(test, st)
    if left:
        return ('review', deviations(test, st, left))
    if st['locks'] or st['answered'] or st['r2']:
        return ('review', None)
    return ('sealed', None)
