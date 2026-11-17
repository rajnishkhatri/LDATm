# LDATm pipeline skills — workspace-binding schema

> The **contract** that makes the six `ldatm-*` pipeline skills (`ldatm-lifecycle`,
> `ldatm-intake`, `ldatm-resolve`, `ldatm-author`, `ldatm-replay`, `ldatm-report`)
> portable across Cursor, Claude Code, and future custom agents. Each skill's
> body uses `{{placeholder}}` tokens resolved from `.ldatm/binding.toml`.

## Resolution order

1. **`.ldatm/binding.toml`** at the workspace root — used directly when present.
2. **First-run auto-adapt** (see `FIRST_RUN.md`): inspect the workspace and subjects
   tree, propose values, **require human confirmation**, and persist `.ldatm/binding.toml`.
   Never execute guessed device or gate commands silently.

## Vocabulary (12 keys)

| Key (`{{placeholder}}`) | Abstracts | LDATm workspace reference value | First-run fill-prompt |
|---|---|---|---|
| `subjects_root` | Gitless external workspace holding binaries, `.env` files, corpora, and runs (ADR 0018 G3). | `/Users/rajnishkhatri/Documents/LDATm-subjects` | "Which external (non-git) directory holds subject binaries, `.env` credentials, and run outputs?" |
| `runs_dir` | Directory where per-run folders (`<run-id>/intake.json`, scripts, logs, verdicts) are written. | `/Users/rajnishkhatri/Documents/LDATm-subjects/runs` | "Which directory under `subjects_root` stores per-run artifacts?" |
| `helpers_dir` | Directory holding zero-LLM stdlib CLIs (`intake_form.py`, `resolve_studio.py`, `report_build.py`, `schema_check.py`). | `tooling/ldatm-skills-bundle/_ldatm` | "Where do the `_ldatm` stdlib CLI helpers and schemas live?" |
| `python_cmd` | Bytecode-free Python command for stdlib CLIs (AC-0.1). | `python3 -B` | "Which Python command runs stdlib helpers with bytecode disabled?" |
| `appium_python` | Python interpreter with `Appium-Python-Client` pinned (ADR 0020). | `/Users/rajnishkhatri/Documents/LDATm-subjects/toolchains/appium-venv/bin/python -B` | "Which virtualenv Python holds `Appium-Python-Client` (`<none>` if not installed yet)?" |
| `vision_python` | Python interpreter with ADR 0019 deterministic local vision pins (`rapidocr`, `cv2 < 5`, `onnxruntime` threads 1/1). | `/Users/rajnishkhatri/Documents/LDATm-subjects/toolchains/vision-venv/bin/python -B` | "Which virtualenv Python holds the local vision stack (`<none>` if unused)?" |
| `appium_url` | Local Appium WebDriver endpoint. | `http://127.0.0.1:4723` | "What URL is the Appium server listening on?" |
| `wda_derived_data` | Prebuilt WebDriverAgent derivedData directory for warm iOS sessions. | `/Users/rajnishkhatri/Documents/LDATm-subjects/toolchains/appium/wda-derived` | "Where is prebuilt WebDriverAgent `derivedData` stored (`<none>` if not prebuilt)?" |
| `default_platform` | Default platform preselected in `ldatm-intake` (`ios` or `android`). | `ios` | "Which platform should `ldatm-intake` preselect (`ios` or `android`)?" |
| `default_run_profile` | Default replay profile (`single` = 1x clean reset; `rehearsal` = 20x streak). | `single` | "Which run profile should `ldatm-intake` preselect (`single` or `rehearsal`)?" |
| `constitution` | Workspace architecture rules-of-record document. | `.cursor/rules/architecture-principles.mdc` | "Which file holds this workspace's binding architecture rules?" |
| `check_gate` | Pre-commit drift/hygiene check command. | `python3 -B tooling/skill-sync/skill_sync.py check` | "Which single command runs the workspace's skill-sync/check gate?" |

## Internal-browser adapter rule (host-detected at runtime)

Skills do **not** fork Markdown per IDE. To open a `http://127.0.0.1:<port>/` UI:
- **Cursor:** start the server via `{{python_cmd}} {{helpers_dir}}/<tool>.py start ...`, open the printed URL with `cursor-ide-browser` (`browser_navigate`), then block on `wait`.
- **Claude Desktop:** start/open via Claude Preview (`preview_start` using `.claude/launch.json` entry `"ldatm-hitl"`, where `"autoVerify": false` and `"autoPort": true`), then block on `wait`.
- **Headless CLI fallback:** pass `--open-os-browser` to `start` if neither IDE internal-browser tool is present.
- **Hard invariant (AC-0.3):** the coding agent MUST NEVER click **Approve** or submit the HITL form on the human's behalf.
