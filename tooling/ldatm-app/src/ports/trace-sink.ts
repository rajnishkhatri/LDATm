/**
 * ADR 0027, rule 5; ADR 0028, rule 1; spec ldatm-author-port §7. Where an adapter puts its model rows. It has two
 * calls and no stage rows (plan §9). Types only. Out of draft since track A, step 1 (AC-CA4.3): a change to these
 * shapes is an amendment to ADR 0028 (rule 2).
 */

import type { Part } from "../wire/events.js";

export type { Part } from "../wire/events.js";

export interface TraceSink {
  modelTurn(row: { part: Part; turn: number; text: string; stopReason?: string }): void;
  thinking(row: { part: Part; turn: number; text: string }): void;
}
