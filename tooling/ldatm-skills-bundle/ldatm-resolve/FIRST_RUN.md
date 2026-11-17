# First run — bind the `ldatm-*` pipeline skills to your workspace

The six `ldatm-*` skills (`ldatm-lifecycle`, `ldatm-intake`, `ldatm-resolve`,
`ldatm-author`, `ldatm-replay`, `ldatm-report`) use `{{placeholder}}` tokens
resolved from `.ldatm/binding.toml` at the workspace root.

## First-run auto-adapt — inspect → propose → confirm → persist

If `.ldatm/binding.toml` does not exist:

1. **Inspect** the workspace and sibling subjects directory (`~/Documents/LDATm-subjects`
   or equivalent) for Appium/vision virtualenvs, simulator binaries, `.env` locations,
   and workspace gate commands.
2. **Propose** a filled `.ldatm/binding.toml` showing every key from `binding.schema.md`.
3. **Require human confirmation** — never launch Appium, boot a simulator, or run a
   guessed gate command until the human confirms the binding.
4. **Persist** `.ldatm/binding.toml`. Later runs read it directly.

Keys set to `<none>` degrade gracefully (for example, `vision_python = "<none>"`
skips the local vision fallback tier and records why).
