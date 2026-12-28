import { useCallback, useEffect, useState } from "react";
import { api, type Log, type Overview } from "./api";
import { duration, frequentEdges } from "./format";
import { PolicyCheck } from "./PolicyCheck";
import { ProcessMap } from "./ProcessMap";
import { Upload } from "./Upload";

export function App() {
  const [logs, setLogs] = useState<Log[] | null>(null);
  const [log, setLog] = useState<number | null>(null);
  const [data, setData] = useState<Overview | null>(null);
  const [percent, setPercent] = useState(2);
  const [error, setError] = useState("");

  const refresh = useCallback(async (select?: number) => {
    try {
      const found = await api.logs();
      setLogs(found);
      setLog(select ?? found[0]?.id ?? null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);
  useEffect(() => void refresh(), [refresh]);

  useEffect(() => {
    if (log === null) return;
    let current = true; // ignore a slow reply for a log that is no longer selected
    setData(null);
    setError("");
    api.overview(log).then(
      (result) => current && setData(result),
      (e: Error) => current && setError(e.message),
    );
    return () => void (current = false);
  }, [log]);

  const edges = data ? frequentEdges(data.edges, data.summary.cases, percent) : [];
  return (
    <main>
      <header>
        <h1>Process Archaeologist</h1>
        {logs && logs.length > 0 && (
          <label>Event log{" "}
            <select value={log ?? ""} onChange={(e) => setLog(Number(e.target.value))}>
              {logs.map((l) => <option key={l.id} value={l.id}>{l.name} (#{l.id})</option>)}
            </select>
          </label>
        )}
      </header>
      <Upload onDone={(id) => void refresh(id)} />
      {error && <p role="alert" className="error">{error}</p>}
      {logs?.length === 0 && <p>No event logs yet. Upload a CSV file to start.</p>}
      {data && log !== null && (
        <>
          <dl className="facts">
            <div><dt>Cases</dt><dd>{data.summary.cases.toLocaleString("en")}</dd></div>
            <div><dt>Events</dt><dd>{data.summary.events.toLocaleString("en")}</dd></div>
            <div><dt>Median duration</dt><dd>{duration(data.summary.median_hours)}</dd></div>
            <div><dt>Slowest 10% take over</dt><dd>{duration(data.summary.p90_hours)}</dd></div>
            <div><dt>Different paths</dt><dd>{data.variants[0]?.total_variants ?? 0}</dd></div>
          </dl>
          <section>
            <h2>How the process really runs</h2>
            <label className="slider">Hide steps seen in fewer than {percent}% of cases
              <input type="range" min="0" max="30" value={percent}
                onChange={(e) => setPercent(Number(e.target.value))} />
            </label>
            <p className="muted">
              Each arrow shows how many times the step happened and its median wait.
              Showing {edges.length} of {data.edges.length} steps.
            </p>
            <ProcessMap activities={data.activities} edges={edges} />
          </section>
          <PolicyCheck key={log} log={log} />
          <section>
            <h2>Most common paths</h2>
            <ol className="variants">
              {data.variants.map((v) => (
                <li key={v.path.join("|")}>
                  <strong>{(v.share * 100).toFixed(1)}%</strong> ({v.cases} cases){" "}
                  {v.path.join(" → ")}
                </li>
              ))}
            </ol>
          </section>
        </>
      )}
    </main>
  );
}
