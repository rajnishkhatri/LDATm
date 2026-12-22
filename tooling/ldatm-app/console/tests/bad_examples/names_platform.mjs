// A view that names the platforms and the runner's engine itself, where a row's own text should.
export const PLATFORMS = ["iOS", "Android"];
export const isIos = (row) => row.platform === "ios";
export const kind = (device) => (device.simulated ? "Simulator" : "an emulator");
export const STEPPER = "langgraph";
export const radios = (scenarios) => scenarios.length;
