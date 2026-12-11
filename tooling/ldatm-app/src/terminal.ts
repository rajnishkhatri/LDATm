export type TerminalPrefix =
  | "no_progress:"
  | "resolve_studio:"
  | "login_profile_miss:"
  | "prose_changed:"
  | "start_record_unavailable:";

/** The helper shapes that end a run. Anything else, including a stamp refusal with another reason, is null. */
export function terminalReason(
  tool: string,
  exitCode: number,
  stdout: string,
  metaReason: string | null,
): TerminalPrefix | null {
  if (exitCode === 4 && stdout.startsWith("resolve_studio:")) return "resolve_studio:";
  if (exitCode === 3 && metaReason !== null && metaReason.startsWith("no_progress:")) return "no_progress:";
  if (exitCode !== 0) {
    const named = jsonReason(stdout);
    if (named === "prose_changed") return "prose_changed:";
    if (named === "start_record_unavailable") return "start_record_unavailable:";
  }
  if (tool === "stamp" && exitCode === 2) {
    const reason = stampReason(stdout);
    if (reason !== null && reason.startsWith("login_profile_miss:")) return "login_profile_miss:";
  }
  return null;
}

function jsonReason(stdout: string): string | null {
  let parsed: unknown;
  try {
    parsed = JSON.parse(stdout);
  } catch {
    return null;
  }
  if (typeof parsed !== "object" || parsed === null) return null;
  const record = parsed as { reason?: unknown; failure_reason?: unknown };
  if (typeof record.reason === "string") return record.reason;
  return typeof record.failure_reason === "string" ? record.failure_reason : null;
}

function stampReason(stdout: string): string | null {
  let parsed: unknown;
  try {
    parsed = JSON.parse(stdout);
  } catch {
    // Not stamp's JSON reason, so this exit 2 is not login_profile_miss.
    return null;
  }
  if (typeof parsed !== "object" || parsed === null || !("reason" in parsed)) return null;
  const reason = (parsed as { reason: unknown }).reason;
  return typeof reason === "string" ? reason : null;
}
