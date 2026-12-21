// The console's numbers, for the page (spec ldatm-console, DR-CN13 and AC-CN5.35; ADR 0032).
// `limits.py` holds the same names with the same values, and a test keeps the two equal (FF-32.17).
// Each line is one name and one plain number.

// DR-CN13's table, in its order.
export const COMMAND_BODY_BYTES = 65536;
export const OPEN_STREAMS = 8;
export const ROWS_PER_REPLY = 2000;
export const RUN_POLL_MS = 500;
export const RUN_LIST_POLL_S = 5;
export const STREAM_COMMENT_S = 15;
export const RECONNECTING_AFTER_S = 2;
export const NO_SIGNAL_AFTER_S = 15;
export const FALLBACK_REQUEST_S = 2;
export const QUIET_S = 120;
export const RUNS_LISTED = 100;
export const LIVE_VIEWERS = 2;
export const FOLLOW_THRESHOLD_PX = 48;
export const ANNOUNCE_EVERY_S = 2;
export const COMMAND_FIRST_ANSWER_S = 3;
export const RUN_WAIT_S = 3600;
export const STOP_CONFIRM_S = 5;
export const OLD_FORM_STOPS_WITHIN_S = 5;

// Numbers the criteria themselves name, outside DR-CN13's table.
export const RUN_ID_MAX_CHARS = 200;
export const SESSION_TOKEN_BYTES = 32;
export const START_MARK_BYTES = 4;
export const DEVICE_CONTROL_PORT = 8100;
export const DEVICE_SCREEN_PORT = 9100;
export const PORTS_READ_TIMEOUT_S = 3;
export const CONSOLE_PORT = 54714;
export const ROW_VALUE_BYTES = 65536;
export const PAGE_PROBE_TIMEOUT_MS = 250;
export const UNWATCHED_RUN_S = 300;
export const PERCENT = 100;
export const PERCENT_PLACES = 3;
export const WIDE_MIN_PX = 1280;
export const MEDIUM_MIN_PX = 760;
export const DEVICE_COLUMN_MIN_PX = 260;
export const DEVICE_COLUMN_MAX_PX = 320;
export const NEEDS_COLUMN_MIN_PX = 320;
export const NEEDS_COLUMN_MAX_PX = 400;
export const CONTROL_MIN_PX = 44;
export const CONTRAST_TEXT = 4.5;
export const CONTRAST_PART = 3;
export const DEVICE_PROBE_TIMEOUT_S = 2;
export const LIVE_HEAD_BYTES = 4096;
export const LIVE_FRAME_BYTES = 8388608;
export const PORTS_READ_EVERY_S = 5;
export const SIGNALLED_KEPT = 200;
