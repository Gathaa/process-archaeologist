import type { Edge } from "./api";

export function duration(hours: number): string {
  if (hours * 60 < 1) return "under 1 min";
  if (hours < 1) return `${Math.round(hours * 60)} min`;
  if (hours < 48) return `${hours.toFixed(1)} h`;
  return `${(hours / 24).toFixed(1)} days`;
}

/** Hide steps seen in fewer than `percent` of cases, so the main process stays readable. */
export function frequentEdges(edges: Edge[], cases: number, percent: number): Edge[] {
  return edges.filter((edge) => (edge.count / cases) * 100 >= percent);
}
