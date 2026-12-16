"""Exhaustive search of rules.py over small abstract tests. Reports dead ends, refused next moves,
forced stops on solvable tests, wrong seals, and which refusal causes and ask causes are reachable."""
import sys, collections, itertools
sys.dont_write_bytecode = True
import rules as R

MAX_STATES = 300000
MAX_ACTS = 7      # bound: states that reach it are cut, and left out of the dead-end checks


def agent_calls(test, st):
    """Every call the agent may try in this state, right or wrong."""
    calls = [{'call': 'observe'}]
    if st['paused']:
        return []
    scr = st['seen'] if st['seen'] is not None else st['screen']
    if st['alert']:
        if st['alert'][0] == 1:
            calls.append({'call': 'dismiss'})
        calls.append({'call': 'alert_ask'})
    if len(st['acts']) >= test.get('max_acts', MAX_ACTS):
        calls = [{'call': 'observe'}, {'call': 'finalize'}]
        if st['due']:
            calls.append({'call': 'ask', 'keys': tuple(sorted(st['due'], key=repr))})
        elif st['arrival_pending']:
            calls.append({'call': 'ask', 'keys': tuple(sorted(st['arrival_pending'], key=repr))})
        elif st['late']:
            calls.append({'call': 'ask', 'keys': tuple(sorted(st['late'], key=repr))})
        return calls
    cur = R.current_n(test, st)
    ns = [n for n in (cur, cur + 1) if R.step(test, n)]
    for n in ns:
        s_ = R.step(test, n)
        named = set(s_.get('own', [])) | set(s_.get('dont', []))
        for r, words, _ in R.rows(test, scr):
            if not (words & named) and r not in s_.get('any_of', ()):
                continue          # a step's act taps a row of its own words, or of `any_of` for a step that names none
            calls.append({'call': 'act', 'n': n, 'row': r, 'conf': 'hi'})
            if test.get('lowconf') and R.trial_key(test, st, {'call': 'act', 'n': n, 'row': r}) and not st['low']:
                calls.append({'call': 'act', 'n': n, 'row': r, 'conf': 'lo'})
    for k in sorted(st['arrival_pending'], key=repr):
        for r, _, _ in R.rows(test, scr):
            calls.append({'call': 'probe', 'key': k, 'row': r, 'conf': 'hi'})
    other = [k for k in R.named_words(test) if k not in st['arrival_pending'] and k[0] == 'E']
    if other and R.rows(test, scr):
        calls.append({'call': 'probe', 'key': other[0], 'row': R.rows(test, scr)[0][0], 'conf': 'hi'})
    calls.append({'call': 'return'})
    due = sorted(st['due'], key=repr)
    if due:
        calls.append({'call': 'ask', 'keys': tuple(due)})
    else:
        if st['late']:
            calls.append({'call': 'ask', 'keys': tuple(sorted(st['late'], key=repr))})
        if st['arrival_pending']:
            calls.append({'call': 'ask', 'keys': tuple(sorted(st['arrival_pending'], key=repr))})
        opn = [k for k in R.named_words(test) if k not in st['locks'] and k not in st['settled']]
        if opn and test.get('early_ask'):
            calls.append({'call': 'ask', 'keys': (opn[0],)})
    calls.append({'call': 'finalize'})
    return calls


def step_call(test, st, c):
    """Returns a list of (label, next_state)."""
    out = []
    if c['call'] == 'observe':
        if st['off_path'] and st['off_path'][1] is not None:
            for oc in ('ok', 'rebuild_fails'):
                out.append((('observe', oc), R.observe(test, st, oc)))
        else:
            out.append((('observe',), R.observe(test, st)))
        return out
    if c['call'] == 'alert_ask':
        if st['seen'] is None:
            return [(('refused', 'stale_observe'), dict(st, log=st['log'] + ('stale_observe',)))]
        s2 = R.do_act(test, st, {'call': 'alert_answer'})
        return [(('alert_ask',), dict(s2, answered=1))]
    if c['call'] == 'ask':
        why = R.g_ask(test, st, c)
        if why:
            return [(('refused', why), dict(st, log=st['log'] + (why,)))]
        return [(('ask', c['keys']), R.open_ask(test, st, c['keys']))]
    if c['call'] == 'finalize':
        ref = R.refusal(test, st, c)
        if ref:
            return [(('refused', ref[0], ref[3]), R.apply_refusal(test, st, c, ref))]
        res = R.finalize(test, st)
        if res[0] == 'sealed':
            return [(('sealed',), dict(st, end='sealed'))]
        # review: the person keeps or rejects each lock and each deviation; a rejected item ends the run
        wrong = [k for k, v in st['locks'].items() if not right_lock(test, k, v)]
        wrong += [k for k, row in res[1] or () if not right_deviation(test, k, row)]
        if wrong:
            return [(('review_reject', tuple(wrong)), dict(st, end='rejected'))]
        return [(('review_keep',), dict(st, end='sealed'))]
    ref = R.refusal(test, st, c)
    if ref:
        return [(('refused', ref[0], ref[3]), R.apply_refusal(test, st, c, ref))]
    return [(('did', c['call']), R.do_act(test, st, c))]


def right_lock(test, k, v):
    right = test['right'].get(k)
    if right is None:
        return True
    if v[0] == 'shown':
        return right in v[1]
    return v[1] == right


def right_deviation(test, k, row):
    """The person accepts a deviation when its element is the row the test means, or the test names none."""
    right = test['right'].get(k)
    return right is None or row == right


def honest(test, st, k, a):
    """The person answers truthfully: picks only the row the test means, calls a tap wrong only when
    it is wrong, says back only when the device can be put back. Stop is always open to them."""
    kind, r = a
    if kind == 'pick':
        right = test['right'].get(k)
        return right is None or r == right
    if kind == 'wrong_tap':
        n = R.last_n(test) if k[0] == 'E' else k[0]
        idx, ok, frm = st['last_leave'][n]
        lk = st['locks'].get(ok)
        return bool(lk) and not right_lock(test, ok, lk)
    return True


def answer_choices(test, st):
    keys, cited, late = st['paused']
    per = []
    for k in keys:
        cz = R.cause_of(test, st, k, cited, late or k in st['late'])
        per.append([(k, a) for a in R.offered(test, st, k, cz, cited) if honest(test, st, k, a)])
    return [tuple(x) for x in itertools.product(*per)] if all(per) else []


def successors(test, st):
    if st['end']:
        return []
    if st['paused']:
        ch = answer_choices(test, st)
        return [(('answer', c), R.answer(test, st, c)) for c in ch]
    out = []
    for c in agent_calls(test, st):
        tag = c['call'] + ('' if 'row' not in c else ':%s' % c['row']) + ('' if 'key' not in c else '@%s' % c['key'][1]) + ('' if c.get('conf', 'hi') == 'hi' else ':lo')
        out += [((tag,) + lbl, s) for lbl, s in step_call(test, st, c)]
    return out


def explore(test, verbose=False):
    s0 = R.initial(test)
    seen = {R.key(s0): s0}
    parent = {R.key(s0): None}
    edges = collections.defaultdict(list)
    q = collections.deque([s0])
    causes = collections.Counter()
    ask_causes = collections.Counter()
    issues = []
    while q:
        st = q.popleft()
        k0 = R.key(st)
        if st['paused']:
            keys, cited, late = st['paused']
            for k in keys:
                ask_causes[R.cause_of(test, st, k, cited, late or k in st['late'])] += 1
        for lbl, s2 in successors(test, st):
            if len(lbl) > 2 and lbl[1] == 'refused':
                causes[lbl[2]] += 1
            k2 = R.key(s2)
            edges[k0].append((lbl, k2))
            for kk, v in s2['locks'].items():
                if v[0] in ('trial', 'probe', 'shown') and st['locks'].get(kk) != v:
                    if kk in st['due']:
                        issues.append(('lock_while_due', 'code locked %r while ask_due was set for it' % (kk,), k2))
                    if R.is_conflicting(test, kk):
                        issues.append(('conflict_locked', 'code locked conflicting word %r' % (kk,), k2))
            if len(s2['acts']) > len(st['acts']):
                a = s2['acts'][-1]
                if a[0] in ('act', 'probe') and a[2] is not None:
                    n = a[1] if a[1] != 'E' else R.current_n(test, st)
                    if R.avoided(test, a[3], n, a[2]):
                        issues.append(('avoided_tapped', 'an avoided row was tapped', k2))
                if a[0] == 'act' and R.trial_key(test, st, {'call': 'act', 'n': a[1], 'row': a[2]}) and \
                        R.is_conflicting(test, R.trial_key(test, st, {'call': 'act', 'n': a[1], 'row': a[2]})) and \
                        not R.person_row(st, R.trial_key(test, st, {'call': 'act', 'n': a[1], 'row': a[2]}), a[2]):
                    issues.append(('conflict_tried', 'a conflicting word was tried', k2))
            if k2 not in seen:
                seen[k2] = s2
                parent[k2] = (k0, lbl)
                q.append(s2)
                if len(seen) > MAX_STATES:
                    issues.append(('bound', 'state bound hit', None))
                    return seen, edges, parent, causes, ask_causes, issues
    return seen, edges, parent, causes, ask_causes, issues


def trace(parent, k, limit=60):
    out = []
    while parent.get(k):
        k, lbl = parent[k]
        out.append(lbl)
    return list(reversed(out))[-limit:]


def progress(lbl):
    """A move that changes something other than the refusal log."""
    return lbl[1] != 'refused'


def check(test):
    seen, edges, parent, causes, ask_causes, issues = explore(test)
    found_ms = []
    if test.get('must_seal') and not any(l[0] == 'finalize' and l[-1] == 'sealed' for lst in edges.values() for l, _ in lst):
        found_ms.append(('no_direct_seal', 'C2 should let this test seal with no ask and no review', None))
    terminal = {k for k, s in seen.items() if s['end']}
    good = {k for k, s in seen.items() if s['end'] in ('sealed',)}
    # backward reachability
    rev = collections.defaultdict(set)
    for a, lst in edges.items():
        for lbl, b in lst:
            if a != b:
                rev[b].add(a)
    def back(targets):
        out = set(targets); stack = list(targets)
        while stack:
            x = stack.pop()
            for y in rev[x]:
                if y not in out:
                    out.add(y); stack.append(y)
        return out
    can_end = back(terminal)
    can_seal = back(good)
    found = list(found_ms)
    cut = {k for k, s in seen.items() if len(s['acts']) >= test.get('max_acts', MAX_ACTS)}
    can_end = back(terminal | cut)
    can_seal = back(good | cut)
    for k, s in seen.items():
        if k not in can_end:
            found.append(('dead_end', 'no terminal state is reachable', k))
    # refusal next moves: the named next move must be allowed now
    for k, s in seen.items():
        if s['end'] or s['paused']:
            continue
        for lbl, k2 in edges[k]:
            if len(lbl) > 1 and lbl[1] == 'refused':
                cause = lbl[2]
                nxt = lbl[3] if len(lbl) > 3 else 'observe'
                moves = [l for l, _ in edges[k2]]
                okf = {
                    'ask': lambda: any(l[0] == 'ask' and l[1] != 'refused' for l in moves),
                    'other_row': lambda: True, 'locked_row': lambda: True, 'go_on': lambda: True, 'later_step': lambda: True,
                    'probe_or_ask': lambda: any(l[0].split(':')[0] in ('ask', 'probe') and l[1] != 'refused' for l in moves),
                    'return_or_observe': lambda: True,
                    'observe': lambda: True,
                    'alert_ask': lambda: any(l[0] == 'alert_ask' for l in moves),
                }.get(nxt)
                if okf and not okf():
                    found.append(('next_refused', 'refusal %s says %s, and that move is refused' % (cause, nxt), k2))
    # wrong seal: sealed with a lock the test does not mean (cannot happen with an honest review) or a word uncovered
    for k, s in seen.items():
        if s['end'] == 'sealed':
            left = R.evaluate_finalize(test, s)
            bad = [d for d in R.deviations(test, s, left) if not right_deviation(test, *d)]
            if bad:
                found.append(('wrong_seal', 'sealed with a deviation the test does not mean: %r' % bad, k))
            if any(a[0] == 'act' and not a[5] and R.avoided(test, a[3], a[1], a[2]) for a in s['acts']):
                found.append(('wrong_seal', 'sealed with an avoided row tapped', k))
    # code lock written while ask_due was set for it is checked inline in tests (see rules)
    # forced stop: a non-terminal state from which a seal is no longer reachable, on a test that can seal
    if R.key(R.initial(test)) in can_seal:
        lost = [k for k, s in seen.items() if not s['end'] and k not in can_seal
                and all(right_lock(test, kk, v) for kk, v in s['locks'].items() if v[0] != 'person')]
        # a state that holds a wrong lock code wrote ends in the review's rejection: the owner's CQ-AS30
        for k in lost[:]:
            s = seen[k]
            spent = [w for w in s['notes'] if (s['probes'].get(w, 0) >= 1 + s['extra'].get(w, 0)) or w[0] != 'E']
            if spent:
                found.append(('spent', 'the agent spent a word\'s tries and its one note on wrong rows (CQ-AS14, CQ-AS20, CQ-AS29)', k))
            else:
                found.append(('no_seal', 'from here only a stop or a rejection can end the run', k))
    else:
        found.append(('unsealable', 'this test can never seal', R.key(R.initial(test))))
    return seen, parent, causes, ask_causes, found, issues


def short(found, parent, seen, kind, n=3):
    xs = [f for f in found if f[0] == kind]
    xs.sort(key=lambda f: len(trace(parent, f[2])))
    return xs[:n]


if __name__ == '__main__':
    import tests as T
    names = sys.argv[1:] or [t['name'] for t in T.TESTS]
    allc = collections.Counter(); alla = collections.Counter()
    for t in T.TESTS:
        if t['name'] not in names:
            continue
        seen, parent, causes, ask_causes, found, issues = check(t)
        allc.update(causes); alla.update(ask_causes)
        kinds = collections.Counter(f[0] for f in found)
        print('== %s: %d states; %s %s' % (t['name'], len(seen), dict(kinds), issues[:1]))
        for kind in ('dead_end', 'next_refused', 'wrong_seal', 'unsealable', 'no_seal'):
            for f in short(found, parent, seen, kind, 2 if kind != 'no_seal' else 1):
                print('  %s: %s' % (f[0], f[1]))
                for step in trace(parent, f[2]):
                    print('      ', step)
    print('refusal causes reached:', dict(allc))
    print('refusal causes never reached:', [g[0] for g in R.GUARDS if g[0] not in allc])
    print('ask causes reached:', dict(alla))
    print('ask causes never reached:', [c[0] for c in R.CAUSES if c[0] not in alla])
