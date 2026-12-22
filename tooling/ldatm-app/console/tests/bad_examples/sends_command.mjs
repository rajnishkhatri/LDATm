// A bad example for AC-CN1.41 (ADR 0032): a page module that sends a command. The source rule must find each way.
export const answer = (fetch, run) => fetch(`/api/runs/${run}/answer`, { method: "POST", body: "{}" });
export const stop = (navigator) => navigator.sendBeacon("/api/runs/x/stop");
export const socket = (WebSocket) => new WebSocket("/api/runs/x/talk");
export const old = (XMLHttpRequest) => new XMLHttpRequest().open("PUT", "/api/runs/x");
