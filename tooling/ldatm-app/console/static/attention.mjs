// The page's signals that a run needs a person (spec ldatm-console, AC-CN1.48 to 1.53; DR-CN11; the plan's §3; ADR 0032).
// The tab's title, a tone, and a system notification, each once for each wait: not again on a reload, a reconnect,
// or in a second tab of the same browser. What the browser gives (the page's local store, the notification and
// sound interfaces) is handed in, so a test hands in stand-ins.
//
// The local store holds whether the sound is on, whether notifications were asked for, and the ids of the newest
// waits already signalled. A notification names the run and the kind of wait, and holds no text a run wrote.
import { SIGNALLED_KEPT } from "./limits.mjs";
import { h, icon } from "./tree.mjs";
import { WAITS } from "./view-timeline.mjs";

export const STORE = "ldatm-console-attention";
const TITLE = "LDATm console";
const NEEDS = "● Needs you";
// One short note, made in the page: a pitch, a level, and how long it sounds.
const PITCH_HZ = 880;
const LEVEL = 0.2;
const QUIET = 0.001;
const NOTE_S = 0.18;

/** What the store holds; a store that is missing or can't be read holds nothing. */
export function read(storage) {
  let held = null;
  try {
    held = JSON.parse(storage?.getItem(STORE) ?? "null");
  } catch {
    held = null; // a store some other page wrote, or a broken one: the page starts again with nothing signalled
  }
  const kept = held !== null && typeof held === "object" && !Array.isArray(held) ? held : {};
  return {
    sound: kept.sound === true,
    notify: kept.notify === true,
    signalled: Array.isArray(kept.signalled) ? kept.signalled.filter((id) => typeof id === "string") : [],
  };
}

export function write(storage, settings) {
  try {
    storage?.setItem(STORE, JSON.stringify({ sound: settings.sound, notify: settings.notify, signalled: settings.signalled }));
  } catch {
    // a store that is full or turned off: the settings hold for this page only
  }
}

/** Every open wait the page knows of: each listed run's, and the open run's own as its rows give them. Each once. */
export function waitsOf(listing, view) {
  const found = new Map();
  for (const run of Array.isArray(listing?.runs) ? listing.runs : []) {
    for (const wait of Array.isArray(run?.waits) ? run.waits : []) {
      if (typeof run.run_id === "string" && typeof wait?.key === "string") found.set(`${run.run_id} ${wait.key}`, { id: `${run.run_id} ${wait.key}`, run: run.run_id, kind: wait.kind });
    }
  }
  if (typeof view?.id === "string") {
    for (const wait of view.waits) found.set(`${view.id} ${wait.key}`, { id: `${view.id} ${wait.key}`, run: view.id, kind: wait.wait });
  }
  return [...found.values()];
}

/** The waits not signalled yet, and the settings with their ids kept: the newest SIGNALLED_KEPT. */
export function fresh(settings, waits) {
  const now = waits.filter((wait) => !settings.signalled.includes(wait.id));
  if (now.length === 0) return { fresh: now, settings };
  return { fresh: now, settings: { ...settings, signalled: [...settings.signalled, ...now.map((wait) => wait.id)].slice(-SIGNALLED_KEPT) } };
}

/** AC-CN1.49: the tab's title. */
export const title = (waits) => (waits.length > 0 ? `${NEEDS} · ${TITLE}` : TITLE);

/** AC-CN1.51: a notification's words: the run and the kind of wait, and nothing a run wrote beside its id. */
export function notice(wait) {
  return { title: "A run needs you", body: `${wait.run}: ${WAITS[wait.kind] ?? "A wait"}`, tag: wait.id };
}

/**
 * The page's sound interface, made or woken. A browser lets a page start sound only after a person's click, so the
 * page makes it when the person turns the sound on; after a reload it sounds once the person has clicked the page.
 */
export function ready(AudioContext, context = null) {
  const sound = context ?? (typeof AudioContext === "function" ? new AudioContext() : null);
  sound?.resume?.();
  return sound;
}

/** AC-CN1.50: one short tone, made in the page. Gives the sound interface it used, or null where there is none. */
export function tone(AudioContext, context = null) {
  const sound = ready(AudioContext, context);
  if (sound === null) return null;
  const note = sound.createOscillator();
  const level = sound.createGain();
  note.frequency.value = PITCH_HZ;
  level.gain.setValueAtTime(LEVEL, sound.currentTime);
  level.gain.exponentialRampToValueAtTime(QUIET, sound.currentTime + NOTE_S);
  note.connect(level).connect(sound.destination);
  note.start();
  note.stop(sound.currentTime + NOTE_S);
  return sound;
}

/** A switch with its state in words (DR-CN11). */
function toggle(intent, words, on, disabled = false) {
  return h("button", { key: intent, class: "switch", type: "button", role: "switch", "data-do": intent, "aria-checked": on ? "true" : "false", disabled },
    h("span", { class: "switch-words" }, words), h("span", { class: "switch-state" }, on ? "On" : "Off"));
}

const BLOCKED = { denied: "The browser blocks notifications for this page.", missing: "This browser can't show notifications." };

/**
 * The attention controls, in the run list's foot (DR-CN11). `permission` is the browser's: "default", "granted",
 * "denied", or "missing" where it has no notification interface (AC-CN1.48). The sound works whatever it is.
 */
export function controls(settings, permission) {
  const blocked = BLOCKED[permission] ?? null;
  return h(
    "div",
    { key: "attention", class: "attention" },
    toggle("sound", "Sound when a run needs you", settings.sound),
    toggle("notify", "Notify me when a run needs you", settings.notify && permission === "granted", blocked !== null),
    blocked === null ? null : h("p", { key: "blocked", class: "attention-note" }, icon("alert"), blocked),
  );
}
