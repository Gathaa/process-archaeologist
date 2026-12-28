export interface Log {
  id: number;
  name: string;
}
export interface Edge {
  source: string;
  target: string;
  count: number;
  median_wait_hours: number;
}
export interface Activity {
  activity: string;
  events: number;
  cases: number;
}
export interface Variant {
  path: string[];
  cases: number;
  share: number;
  total_variants: number;
}
export interface Overview {
  summary: { events: number; cases: number; median_hours: number; p90_hours: number };
  activities: Activity[];
  edges: Edge[];
  variants: Variant[];
}
export interface RuleResult {
  rule: string;
  status: "passed" | "violated" | "not_checked";
  unknown_activities: string[];
  violations: { case_id: string; evidence: string }[];
}
export interface Step {
  activity: string;
  occurred_at: string;
  actor: string | null;
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, init);
  } catch {
    throw new Error("Cannot reach the server.");
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = body?.detail;
    throw new Error(typeof detail === "string" ? detail : `Request failed (${response.status}).`);
  }
  return body as T;
}

export const api = {
  logs: () => call<Log[]>("/logs"),
  overview: (log: number) => call<Overview>(`/logs/${log}/overview`),
  history: (log: number, id: string) =>
    call<Step[]>(`/logs/${log}/cases/${encodeURIComponent(id)}`),
  check: (log: number, policy: string) =>
    call<RuleResult[]>(`/logs/${log}/check`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ policy }),
    }),
  upload: (form: FormData) => call<{ id: number }>("/logs", { method: "POST", body: form }),
};
