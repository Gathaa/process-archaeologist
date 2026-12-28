import { useState } from "react";
import { api, type RuleResult, type Step } from "./api";
import demoPolicy from "../../policies/procurement.yaml?raw";

const STATUS = { passed: "Passed", violated: "Violated", not_checked: "Not checked" };

export function PolicyCheck({ log }: { log: number }) {
  const [text, setText] = useState(demoPolicy);
  const [results, setResults] = useState<RuleResult[]>([]);
  const [open, setOpen] = useState<{ id: string; steps: Step[] } | null>(null);
  const [error, setError] = useState("");

  async function attempt(work: () => Promise<void>) {
    try {
      setError("");
      await work();
    } catch (e) {
      setError((e as Error).message);
    }
  }
  const check = () =>
    attempt(async () => {
      setOpen(null);
      setResults([]);
      setResults(await api.check(log, text));
    });
  const show = (id: string) => attempt(async () => setOpen({ id, steps: await api.history(log, id) }));

  return (
    <section>
      <h2>Policy check</h2>
      <div className="columns">
        <div>
          <label htmlFor="policy">Rules (YAML)</label>
          <textarea id="policy" value={text} onChange={(e) => setText(e.target.value)}
            spellCheck={false} rows={16} />
          <button onClick={check}>Check policy</button>
          {error && <p role="alert" className="error">{error}</p>}
        </div>
        <div>
          {results.map((r) => (
            <details key={r.rule}>
              <summary>
                <span className={`status ${r.status}`}>{STATUS[r.status]}</span> {r.rule}
                {r.violations.length > 0 && <strong> · {r.violations.length} cases</strong>}
              </summary>
              {r.unknown_activities.length > 0 && (
                <p>Not in this log: {r.unknown_activities.join(", ")}</p>
              )}
              <ul>
                {r.violations.slice(0, 50).map((v) => (
                  <li key={v.case_id}>
                    <button className="link" onClick={() => show(v.case_id)}>{v.case_id}</button>{" "}
                    {v.evidence}
                  </li>
                ))}
              </ul>
              {r.violations.length > 50 && <p className="muted">Showing the first 50.</p>}
            </details>
          ))}
        </div>
      </div>
      {open && (
        <div className="history">
          <h3>Case {open.id} <span className="muted">(times in UTC)</span></h3>
          <ol>
            {open.steps.map((s, i) => (
              <li key={i}>
                <time>{s.occurred_at.slice(0, 16).replace("T", " ")}</time> {s.activity}
                {s.actor && <span className="muted"> by {s.actor}</span>}
              </li>
            ))}
          </ol>
        </div>
      )}
    </section>
  );
}
