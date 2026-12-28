import dagre from "@dagrejs/dagre";
import type { Activity, Edge } from "./api";
import { duration } from "./format";

const WIDTH = 190;
const HEIGHT = 50;

export function ProcessMap({ activities, edges }: { activities: Activity[]; edges: Edge[] }) {
  const graph = new dagre.graphlib.Graph();
  graph.setGraph({ rankdir: "TB", nodesep: 50, ranksep: 60, marginx: 20, marginy: 20 });
  graph.setDefaultEdgeLabel(() => ({}));
  const used = new Set(edges.flatMap((edge) => [edge.source, edge.target]));
  const shown = activities.filter((a) => used.has(a.activity));
  for (const a of shown) graph.setNode(a.activity, { width: WIDTH, height: HEIGHT });
  for (const e of edges) graph.setEdge(e.source, e.target, { width: 110, height: 18, labelpos: "c" });
  if (shown.length === 0) return <p className="muted">No steps are this common. Lower the slider.</p>;
  dagre.layout(graph);

  const { width = 0, height = 0 } = graph.graph();
  const busiest = Math.max(...edges.map((edge) => edge.count));
  return (
    <div className="map">
      <svg width={width} height={height} role="img" aria-label="Process map">
        <defs>
          <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="12" markerHeight="12"
            markerUnits="userSpaceOnUse" orient="auto-start-reverse">
            <path d="M0 0L10 5L0 10z" className="arrow" />
          </marker>
        </defs>
        {edges.map((e) => {
          const line = graph.edge(e.source, e.target);
          const path = line.points.map((p: { x: number; y: number }, i: number) => `${i ? "L" : "M"}${p.x} ${p.y}`).join("");
          return (
            <path key={`${e.source}→${e.target}`} d={path} className="edge" strokeWidth={1 + (5 * e.count) / busiest}
              markerEnd="url(#arrow)" />
          );
        })}
        {edges.map((e) => {
          // Drawn after every line, so no line crosses a label.
          const { x, y } = graph.edge(e.source, e.target) as { x: number; y: number };
          return (
            <text key={`${e.source}→${e.target}`} x={x} y={y + 4} className="edge-label">
              {e.count} · {duration(e.median_wait_hours)}
            </text>
          );
        })}
        {shown.map((a) => {
          const { x, y } = graph.node(a.activity);
          return (
            <g key={a.activity} transform={`translate(${x - WIDTH / 2} ${y - HEIGHT / 2})`}>
              <title>{a.activity}</title>
              <rect width={WIDTH} height={HEIGHT} rx="6" className="node" />
              <text x={WIDTH / 2} y="21" className="node-name">
                {a.activity.length > 26 ? `${a.activity.slice(0, 25)}…` : a.activity}
              </text>
              <text x={WIDTH / 2} y="38" className="node-count">{a.cases} cases</text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}
