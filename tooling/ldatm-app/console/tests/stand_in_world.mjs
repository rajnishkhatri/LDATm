// A stand-in for what a browser gives a page beside its document: a clock with its timers, `EventSource` and `fetch`.
// Written by hand for the page's tests. No network and no real clock: a test steps the time itself.

/** Let what was started finish: every promise that is ready, with no wait on a clock. */
export const settle = () => new Promise((resolve) => setImmediate(resolve));

/** A page's world, all by hand: a clock with its timers, the streams the client opened, and the requests it made. */
export function world() {
  const w = { now: 0, failing: false, timers: [], nextTimer: 1, streams: [], asked: [], answer: () => { throw new Error("no answer was set"); }, events: [], states: [] };

  w.setTimeout = (run, ms) => {
    w.timers.push({ id: w.nextTimer, at: w.now + ms, run });
    w.nextTimer += 1;
    return w.nextTimer - 1;
  };
  w.clearTimeout = (id) => {
    w.timers = w.timers.filter((timer) => timer.id !== id);
  };
  /** Move the clock on, running each timer at its own moment, and let what it started finish. */
  w.pass = async (ms) => {
    const end = w.now + ms;
    for (;;) {
      const due = w.timers.filter((timer) => timer.at <= end).sort((a, b) => a.at - b.at || a.id - b.id)[0];
      if (!due) break;
      w.timers = w.timers.filter((timer) => timer !== due);
      w.now = due.at;
      due.run();
      await settle();
    }
    w.now = end;
    await settle();
  };

  w.EventSource = class {
    constructor(url) {
      Object.assign(this, { url, listeners: {}, closed: false, onopen: null, onerror: null });
      w.streams.push(this);
      if (w.failing) queueMicrotask(() => this.drops()); // a stream that can't be opened fails as soon as it is tried
    }
    addEventListener(kind, run) {
      this.listeners[kind] = run;
    }
    close() {
      this.closed = true;
    }
    // What a test does to a stream.
    opens() {
      this.onopen?.({});
    }
    sends(kind, data, id = "") {
      this.listeners[kind]?.({ data: JSON.stringify(data), lastEventId: id });
    }
    drops() {
      this.onerror?.({});
    }
  };

  w.fetch = async (url, options) => {
    w.asked.push({ url, at: w.now, options });
    return w.answer(url);
  };
  w.up = (reply) => ({ ok: true, status: 200, json: async () => reply });
  w.down = () => {
    throw new TypeError("the server did not answer");
  };
  w.open = () => w.streams.filter((stream) => !stream.closed);
  /** A repeating timer, made of the one above, so `pass` runs it at each of its moments. */
  w.setInterval = (run, ms) => {
    const again = () => {
      run();
      w.setTimeout(again, ms);
    };
    return w.setTimeout(again, ms);
  };
  return w;
}

