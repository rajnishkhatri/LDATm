# Handoff — R18 publish failure and MB32 readiness

**Date:** 2026-11-19. **Read this in a fresh thread. Do not re-run the publish tap unless you mean to.** Law: [`../specs/ldatm-measurement-baseline.spec.md`](../specs/ldatm-measurement-baseline.spec.md). Board: [`ldatm-measurement-baseline.tasks.md`](ldatm-measurement-baseline.tasks.md).

Governance: OSS subject only, files under `~/Documents/LDATm-subjects/` (no Git remote). No ADR 0018 spike. Indicative, never gate-2 evidence. `tooling/ldatm-authoring-skill/` stays byte-frozen. Nothing in this handoff is a bank app, a secret, or a tunnel password.

The readiness scripts and the capture notes are **not in this repository**. They are on the subjects disk. This commit only records the board and this handoff.

## What to check

Two closed facts, then one set of commands you can re-run.

### 1. R18, and the second attempt (MB31)

R18 (2026-11-15) is **FAIL**. After the site's canonical URL was made to follow the request host, login worked, two Publish taps showed "An error occured" / "Something went wrong", the phone logged `post-coordinator-post-publish-failed: remoteAPIUnavailable`, Apache saw no write after login, and `wp_posts` gained no post. Record: `~/Documents/LDATm-subjects/captures/r18-serverwrite/R18-OUTCOME.md`. The original repro is `~/Documents/LDATm-subjects/scripts/r18-serverwrite.py`. **Do not run it.** It truncates `captures/r18-serverwrite/r18-publish.log`. That log was still 2282 bytes, dated 2026-11-15, after MB31.

MB31 (2026-11-19) is the same failure on a fresh host. **FAIL, class app.**

- Copy used: `~/Documents/LDATm-subjects/scripts/mb31-serverwrite.py` (evidence only under `captures/mb31-serverwrite/`).
- Dead site `certain-exceptional-comparable-westminster.trycloudflare.com` was removed. Login on `accessing-accuracy-stunning-treating.trycloudflare.com` succeeded. The site button showed that host.
- One Publish tap. Phone log at 18:14:15: `remoteAPIUnavailable`. Apache has the login `POST /xmlrpc.php` and no later app request. `wp_posts` stayed at the two seeded posts.
- Notes: `captures/mb31-serverwrite/NOTES.md`, `phone-log.txt`, `mb31-publish.log`, `publish-publish.png`.

What this rules out: a stale saved host, App Transport Security (`NSAllowsArbitraryLoads` is true), and "self-hosted has no publish API." WordPressKit `c3eeb90` (the pin for tag 25.4.2) implements XML-RPC `wp.newPost` on `PostServiceRemoteExtended`. `PostRepository` still throws `remoteAPIUnavailable` before any request when `forBlog` returns nil or the object fails that cast. Login used XML-RPC. Publish did not.

### 2. MB32 readiness

Manifest: `~/Documents/LDATm-subjects/readiness/org.wordpress.json` (bundle `org.wordpress`).

Commands: `~/Documents/LDATm-subjects/readiness/bin/ldatm_readiness.py`.

Teardown, for the batch driver after report: `~/Documents/LDATm-subjects/readiness/teardown.json` (`tunnel-down`). It signals only the pid in that run's `tunnel.pid`.

Hand run, 2026-11-19, directory `captures/mb32-readiness/run`, env `LDATM_RUN_DIR`, `LDATM_SUBJECTS_ROOT`, `LDATM_ENV_PATH` (`wordpress-localhost/.env`), `LDATM_TEST_PATH` set but unused by these commands:

| Command | Exit | What it showed |
|---|---|---|
| `tunnel-up` | 0 | Host written to `tunnel-host.txt`. Site JSON `url` and `home` were that host. |
| `reset` | 0 | `baseline.sql` restored. |
| `backend` | 0 | `http://127.0.0.1:8888/wp-json/` named the local site. |
| `category` | 0 | `mobile-qa` present. Applies only to `post-with-category-and-tag.md`. Cause on fail: `app`. |
| `media` | 0 | 1×1 PNG uploaded and deleted. Applies only to `featured-image-add-remove.md`. Cause on fail: `environment`. |
| `users` | 1 | Permanent. WordPress iOS 25.4.2 hides People on a self-hosted site. Applies only to `users-screen-loads.md`. Cause: `app`. |
| `write` | 1 | Because MB31 is FAIL. Applies to `create-blank-page.md`, `create-scheduled-post.md`, `featured-image-add-remove.md`, `post-with-category-and-tag.md`, `text-post-publish.md`. Cause: `app`. |
| `tunnel-down` | 0 | Stopped that run's cloudflared only. |

`tunnel-up` resolves the new name with `dig` and pins `curl` to that address. A brand-new quick-tunnel name can be invisible to `curl`/`getaddrinfo` for a while after `dig` already has it. The iPhone uses the system resolver, not `dig`. MB42 has to show the app itself can open the host written in `tunnel-host.txt`.

The write canary does **not** tap Publish again. It exits 1 while the installed binary is the 25.4.2 build MB31 already failed. The users check is the same kind of build fact.

## Four 2026-11-18 states (from MB31)

| State | Cause | Detectable before authoring | Applies to |
|---|---|---|---|
| Refused publish | app | yes — the write canary | the five write tests above |
| Stuck featured-image upload | environment | yes — the media upload | `featured-image-add-remove.md` |
| Empty category list | app | yes — `mobile-qa` must be on the server | `post-with-category-and-tag.md` |
| Missing Users menu | app | yes — permanent on this build | `users-screen-loads.md` |

With MB31 FAIL, write tests and the users test stop at readiness. Gallery, image-optimization, undo-redo, and view-site do not hit those checks.

## Re-run, if you want to see it yourself

From any directory, with a new run folder:

```bash
export LDATM_RUN_DIR="$HOME/Documents/LDATm-subjects/captures/mb32-reread/run"
export LDATM_SUBJECTS_ROOT="$HOME/Documents/LDATm-subjects"
export LDATM_ENV_PATH="$HOME/Documents/LDATm-subjects/wordpress-localhost/.env"
mkdir -p "$LDATM_RUN_DIR"
PY="$HOME/Documents/LDATm-subjects/readiness/bin/ldatm_readiness.py"
python3 -B "$PY" tunnel-up    # expect 0; tunnel-host.txt appears
python3 -B "$PY" backend      # expect 0
python3 -B "$PY" category     # expect 0
python3 -B "$PY" users        # expect 1
python3 -B "$PY" write        # expect 1
python3 -B "$PY" tunnel-down  # expect 0
```

`reset` restores the database. Skip it unless you mean to. Do not print `.env`.

## Left for MB42 (other session)

Live provision on the device, not another offline re-read. Manifest must load without `invalid`, `tunnel-host.txt` must appear in the run folder, the users test must fail readiness on `users-menu` / `app`, a write test must fail on `write-canary` / `app`, and after restore a non-write test (gallery) must reach `readiness.status: passed`. Because MB31 is FAIL, a write test does not pass readiness after restore. One full lifecycle on a failing case must leave no `author-meta.json` and no script in that run folder.
