export type TerminalPrefix = "no_progress:" | "resolve_studio:" | "login_profile_miss:";

/** The three helper shapes. Anything else, including a stamp refusal with another reason, is null. */
export function terminalReason(
  tool: string,
  exitCode: number,
  stdout: string,
  metaReason: string | null,
): TerminalPrefix | null {
  if (exitCode === 4 && stdout.startsWith("resolve_studio:")) return "resolve_studio:";
  if (exitCode === 3 && metaReason !== null && metaReason.startsWith("no_progress:")) return "no_progress:";
  if (tool === "stamp" && exitCode === 2) {
    const reason = stampReason(stdout);
    if (reason !== null && reason.startsWith("login_profile_miss:")) return "login_profile_miss:";
  }
  return null;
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
