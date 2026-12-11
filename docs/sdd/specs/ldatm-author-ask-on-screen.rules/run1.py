import sys, time
sys.dont_write_bytecode = True
import explore as E, tests as T, rules as R, collections
name = sys.argv[1]
t = [x for x in T.TESTS if x['name'] == name][0]
t0 = time.time()
seen, parent, causes, ask_causes, found, issues = E.check(t)
kinds = collections.Counter(f[0] for f in found)
ik = collections.Counter(i[0] for i in issues)
print('== %s: %d states in %.1fs; %s %s' % (name, len(seen), time.time() - t0, dict(kinds), dict(ik)))
for i in issues[:2]:
    print('  ISSUE', i[0], i[1])
    if i[2]:
        [print('      ', s) for s in E.trace(parent, i[2])]
for kind in ('dead_end', 'next_refused', 'wrong_seal', 'unsealable', 'no_seal'):
    for f in E.short(found, parent, seen, kind, 2 if kind != 'no_seal' else 1):
        print('  %s: %s' % (f[0], f[1]))
        for s in E.trace(parent, f[2]):
            print('      ', s)
print('causes', dict(causes)); print('ask causes', dict(ask_causes))
