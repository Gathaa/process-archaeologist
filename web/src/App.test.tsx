import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { App } from "./App";
import { duration, frequentEdges } from "./format";

const overview = {
  summary: { events: 20, cases: 10, median_hours: 5, p90_hours: 72 },
  activities: [
    { activity: "Ask", events: 10, cases: 10 },
    { activity: "Approve", events: 10, cases: 10 },
  ],
  edges: [{ source: "Ask", target: "Approve", count: 10, median_wait_hours: 5 }],
  variants: [{ path: ["Ask", "Approve"], cases: 10, share: 1, total_variants: 1 }],
};
const violated = {
  rule: "Approve within 3 days", status: "violated", unknown_activities: [],
  violations: [{ case_id: "PR-7", evidence: "90 hours from Ask to Approve" }],
};
const reply = (body: unknown, status = 200) =>
  Promise.resolve({ ok: status < 400, status, json: async () => body } as Response);
const server = vi.fn();

beforeEach(() => {
  server.mockReset().mockImplementation((url: string) => {
    if (url.endsWith("/overview")) return reply(overview);
    if (url.endsWith("/check")) return reply([violated]);
    if (url.includes("/cases/")) {
      return reply([{ activity: "Ask", occurred_at: "2026-01-01T08:00:00Z", actor: "Ann" }]);
    }
    return reply([{ id: 3, name: "Demo" }]);
  });
  vi.stubGlobal("fetch", server);
});
afterEach(cleanup);

it("draws the process map for the newest log", async () => {
  render(<App />);
  await screen.findByRole("img", { name: "Process map" });
  expect(screen.getByText("10 · 5.0 h")).toBeTruthy();
});

it("goes from a violated rule to the history of a case", async () => {
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "Check policy" }));
  fireEvent.click(await screen.findByText("PR-7"));
  await screen.findByRole("heading", { name: /Case PR-7/ });
  expect(screen.getByText("by Ann")).toBeTruthy();
});

it("shows the server's explanation when a policy is invalid", async () => {
  render(<App />);
  const button = await screen.findByRole("button", { name: "Check policy" });
  server.mockImplementation(() => reply({ detail: "The policy is not valid YAML" }, 422));
  fireEvent.click(button);
  expect((await screen.findByRole("alert")).textContent).toBe("The policy is not valid YAML");
});

it("formats durations and hides rare steps", () => {
  expect([duration(0), duration(0.5), duration(5), duration(72)]).toEqual(["under 1 min", "30 min", "5.0 h", "3.0 days"]);
  const edge = { source: "a", target: "b", median_wait_hours: 1 };
  const edges = [{ ...edge, count: 1 }, { ...edge, count: 50 }];
  expect(frequentEdges(edges, 100, 5)).toEqual([edges[1]]);
});
