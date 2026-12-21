// Stand-ins for what a browser gives the page beside its document: the page's local store, the notification
// interface and the sound interface. No browser runs in a test (the brief's hard limits); no sound file is anywhere.

/** The page's local store, as a browser gives it: text by name. Two tabs of one browser share one. */
export function store(held = {}) {
  const items = new Map(Object.entries(held));
  return { getItem: (name) => items.get(name) ?? null, setItem: (name, value) => items.set(name, String(value)), items };
}

/** The notification interface, with a permission a test sets, and every notification shown kept. */
export function notices(permission = "default", answer = "granted") {
  const shown = [];
  const asked = [];
  class Notification {
    constructor(title, options) {
      shown.push({ title, ...options });
    }
    static requestPermission() {
      asked.push(true);
      Notification.permission = answer;
      return Promise.resolve(answer);
    }
  }
  Notification.permission = permission;
  return { Notification, shown, asked };
}

/** The sound interface: each tone made is kept, with what it was made of. No sound file is anywhere. */
export function sounds() {
  const made = [];
  class AudioContext {
    constructor() {
      this.currentTime = 0;
      this.destination = { kind: "speakers" };
      this.state = "running";
      made.push(this);
      this.notes = [];
    }
    createOscillator() {
      const note = { frequency: { value: 0 }, connect: (to) => to, start: () => { note.started = true; }, stop: () => {} };
      this.notes.push(note);
      return note;
    }
    createGain() {
      return { gain: { setValueAtTime() {}, exponentialRampToValueAtTime() {} }, connect: (to) => to };
    }
    resume() {
      return Promise.resolve();
    }
  }
  return { AudioContext, made, tones: () => made.flatMap((context) => context.notes).filter((note) => note.started).length };
}
