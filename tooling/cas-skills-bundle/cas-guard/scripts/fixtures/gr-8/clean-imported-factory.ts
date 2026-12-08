// A factory imported from another file isn't followed, so it isn't judged.
import { makeApprover } from "./approve";
export const options = { permissionMode: "default", canUseTool: makeApprover("ops") };
