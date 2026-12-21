"""The console's numbers, in one place (spec ldatm-console, DR-CN13 and AC-CN5.35; ADR 0032).

`static/limits.mjs` holds the same names with the same values for the page, and a test keeps the two equal
(FF-32.17). No other file of the console's code holds one of these values as a literal. Each line is one name and
one plain number, so the test can read both files without running either.
"""

# DR-CN13's table, in its order.
COMMAND_BODY_BYTES = 65536  # a command's body: 64 KB
OPEN_STREAMS = 8  # open streams
ROWS_PER_REPLY = 2000  # rows in one reply
RUN_POLL_MS = 500  # how often an open run's files are read
RUN_LIST_POLL_S = 5  # how often the run list is read
STREAM_COMMENT_S = 15  # the stream's comment line
RECONNECTING_AFTER_S = 2  # "Reconnecting"
NO_SIGNAL_AFTER_S = 15  # then "No signal"
FALLBACK_REQUEST_S = 2  # the fallback's request
QUIET_S = 120  # quiet
RUNS_LISTED = 100  # runs listed, and every run that needs a person
LIVE_VIEWERS = 2  # live viewers
FOLLOW_THRESHOLD_PX = 48  # the follow threshold
ANNOUNCE_EVERY_S = 2  # announcements: one every
COMMAND_FIRST_ANSWER_S = 3  # a command's first answer
RUN_WAIT_S = 3600  # the wait a start and a resume pass
STOP_CONFIRM_S = 5  # "Really stop?"
OLD_FORM_STOPS_WITHIN_S = 5  # the old form's server stops within

# Numbers the criteria themselves name, outside DR-CN13's table.
RUN_ID_MAX_CHARS = 200  # AC-CN0.6: a run id's longest length
SESSION_TOKEN_BYTES = 32  # AC-CN0.12: random bytes in the session token
START_MARK_BYTES = 4  # the plan's section 3: the start mark is eight hex characters
DEVICE_CONTROL_PORT = 8100  # AC-CN0.14: the device's control port
DEVICE_SCREEN_PORT = 9100  # AC-CN0.14: the device's screen port
PORTS_READ_TIMEOUT_S = 3  # AC-CN0.14: the longest one port-reading command may take
CONSOLE_PORT = 54714  # the approval sheet's item D1: the port the console is served on by default
ROW_VALUE_BYTES = 65536  # DR-CN4: the longest value a console row may hold, 64 KB
PAGE_PROBE_TIMEOUT_MS = 250  # AC-CN1.38: the longest the server waits to see whether a form's page answers
UNWATCHED_RUN_S = 300  # the plan's section 3: a run nobody watches is dropped from memory after five minutes
PERCENT = 100  # AC-CN1.30: a marker's box is given in percent of the picture
PERCENT_PLACES = 3  # AC-CN1.30: the digits after the point in each of a box's four percentages
WIDE_MIN_PX = 1280  # AC-CN5.4: the window's width from which the three regions are three columns
MEDIUM_MIN_PX = 760  # AC-CN5.5: the window's width from which the Device region is on the left
DEVICE_COLUMN_MIN_PX = 260  # AC-CN5.4: the Device column's least width
DEVICE_COLUMN_MAX_PX = 320  # AC-CN5.4: the Device column's greatest width
NEEDS_COLUMN_MIN_PX = 320  # AC-CN5.4: the Needs you column's least width
NEEDS_COLUMN_MAX_PX = 400  # AC-CN5.4: the Needs you column's greatest width
CONTROL_MIN_PX = 44  # AC-CN5.6: a control's least height in a window under 760 px
CONTRAST_TEXT = 4.5  # AC-CN5.15: the least contrast of a text and its background
CONTRAST_PART = 3  # AC-CN5.15: the least contrast of a control's border, an icon and the focus ring
DEVICE_PROBE_TIMEOUT_S = 2  # DR-CN6: the longest a look at the device's screen stream on this Mac may take
LIVE_HEAD_BYTES = 4096  # AC-CN1.34: the longest head the device's stream, or one of its parts, may send
LIVE_FRAME_BYTES = 8388608  # AC-CN1.34: the largest picture the live pass-through passes on, 8 MB
PORTS_READ_EVERY_S = 5  # AC-CN0.14: turning Live on reads the ports again at most once in this time
SIGNALLED_KEPT = 200  # the plan's section 3: the page keeps the ids of the newest 200 waits it signalled
