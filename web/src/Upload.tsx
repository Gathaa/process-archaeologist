import { type FormEvent, useState } from "react";
import { api } from "./api";

const COLUMNS = [
  ["case_column", "Case column", "case_id"],
  ["activity_column", "Activity column", "activity"],
  ["time_column", "Time column", "timestamp"],
  ["actor_column", "Person column (optional)", "actor"],
] as const;

export function Upload({ onDone }: { onDone: (id: number) => void }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true);
    setError("");
    try {
      const { id } = await api.upload(new FormData(form));
      form.reset();
      onDone(id);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <details className="upload">
      <summary>Upload an event log</summary>
      <form onSubmit={submit}>
        <label>CSV file <input type="file" name="file" accept=".csv" required /></label>
        {COLUMNS.map(([name, label, value]) => (
          <label key={name}>{label} <input name={name} defaultValue={value} /></label>
        ))}
        <button disabled={busy}>{busy ? "Uploading…" : "Upload"}</button>
      </form>
      {error && <p role="alert" className="error">{error}</p>}
    </details>
  );
}
