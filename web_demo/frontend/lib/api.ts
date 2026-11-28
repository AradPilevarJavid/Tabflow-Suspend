import type { ZodType } from "zod";
import { creationSchema, responseSchema, snapshotSchema, type CommandRequest } from "@/types/session";

export class ApiError extends Error {
  constructor(readonly status: number, message: string) { super(message); }
}

async function request<T>(path: string, schema: ZodType<T>, init: RequestInit = {}): Promise<T> {
  const response = await fetch(path, { ...init, cache: "no-store", signal: AbortSignal.timeout(10_000) });
  if (!response.ok) {
    const message: Record<number, string> = {
      404: "This session expired or the server restarted.", 409: "This session has ended.",
      422: "Enter a single non-empty command of at most 4,096 characters.",
      429: "This session has reached its command limit. Start a new session to continue.",
      503: "The server is at capacity. Try again in a moment.",
    };
    throw new ApiError(response.status, message[response.status] ?? "The Python API could not complete the request.");
  }
  const data: unknown = await response.json();
  const decoded = schema.safeParse(data);
  if (!decoded.success) throw new ApiError(502, "The Python API returned an unexpected response.");
  return decoded.data;
}

const sessionPath = (id: string) => `/api/sessions/${encodeURIComponent(id)}`;
export const api = {
  create: () => request("/api/sessions", creationSchema, { method: "POST" }),
  state: (id: string) => request(`${sessionPath(id)}/state`, snapshotSchema),
  command: (id: string, body: CommandRequest) => request(`${sessionPath(id)}/commands`, responseSchema, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  }),
};
