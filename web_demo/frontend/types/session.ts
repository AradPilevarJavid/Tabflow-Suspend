import { z } from "zod";

const id = z.string().regex(/^[1-9][0-9]*$/);
const tab = z.object({
  id, parent_id: id.nullable(), visits: z.number(), idle: z.number(), bonus: z.number(),
  base_score: z.number(), score: z.number(), score_display: z.string(),
  active_children: z.number().int().nonnegative(), eligible: z.boolean(),
});
const traversals = z.object({ preorder: z.string(), inorder: z.string(), postorder: z.string() });
const heap = z.object({ kind: z.literal("binary"), entries: z.array(z.object({
  tab_id: id, score: z.number(), score_display: z.string(),
})) });
export const snapshotSchema = z.object({
  formula: z.string().nullable(), formula_set: z.boolean(), traversals: traversals.nullable(),
  ended: z.boolean(), heap_backend: z.literal("binary"), active_tabs: z.array(tab),
  suspended_tabs: z.array(tab), heap,
});
export const creationSchema = z.object({ session_id: z.string().min(1), state: snapshotSchema });
export const responseSchema = z.object({ output: z.array(z.string()), state: snapshotSchema });
export type Tab = z.infer<typeof tab>;
export type SessionSnapshot = z.infer<typeof snapshotSchema>;
export type FormulaTraversals = z.infer<typeof traversals>;
export type HeapSnapshot = z.infer<typeof heap>;
export type CommandRequest = { command: string };
export type CommandResponse = z.infer<typeof responseSchema>;
