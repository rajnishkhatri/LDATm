// A bad example for AC-CN5.36 (ADR 0032): page code that imports from outside its own folder.
import { h } from "https://cdn.example.com/preact.mjs";
import htm from "htm";
import { ROW_TYPES } from "../../src/wire/events.js";
import { OPEN_STREAMS } from "./limits.mjs";

export const later = () => import("./no-such-module.mjs");
export const all = [h, htm, ROW_TYPES, OPEN_STREAMS];
