# Process Archaeologist

Companies write down how a process should run. Their systems record how it really runs. This app reads an event log from an ERP or similar system, draws the real process, and lists every case that broke the rules, with the evidence.

![Process map, policy check and the history of one case](docs/screenshot.png)

## Try it

With Docker:

```bash
docker compose up --build
```

Open http://localhost:8000. A demo procurement log is already loaded, so select **Check policy** to see the violations.

## What it answers

- **How does the process really run?** A map of every step, with counts and median waits.
- **Where does time go?** Case durations and the wait before each step.
- **How many different paths exist?** Each distinct route, ranked by how common it is.
- **Which cases broke policy?** For example, someone approved their own request, or an invoice was paid before the goods arrived.

## Policies are plain YAML

```yaml
rules:
  - name: Requester cannot approve
    type: different_people
    first: Create request
    second: Approve request
```

| Rule type | Meaning |
|---|---|
| `precedes` | `second` needs an earlier `first` |
| `not_after` | `activity` may not happen once `after` has happened |
| `at_most_once` | `activity` may not repeat in a case |
| `different_people` | One person may not do both activities |
| `within_hours` | `end` must follow `start` within `hours` |

The full demo policy is in [policies/procurement.yaml](policies/procurement.yaml).

## How I know it is correct

- **Checked against a reference library.** On a real log of 1,434 permit cases, the step counts and paths are identical to [pm4py](https://github.com/process-intelligence-solutions/pm4py): 99 distinct steps and 116 distinct paths. CI repeats this on every push.
- **Planted violations.** The demo generator breaks rules in known cases. A test requires the checks to find all of those cases and no others.
- **Real database in tests.** The logic is SQL, so the tests run on PostgreSQL rather than mocks.

## Design decisions

- **The analysis runs in SQL.** Window functions pair each event with the next one, so events never have to be loaded into Python.
- **No AI in the verdict.** An auditor must be able to trace every finding to rows in the log, so the rules are deterministic.
- **A misspelt activity is not a pass.** If a rule names an activity that the log does not contain, it is reported as "not checked".
- **Ties keep file order.** Two events with the same time stay in the order they had in the file.
- **Imports are all or nothing.** One bad row rejects the file and names the line.

## Speed

Measured on a two-core machine with 494,898 generated events: 4.2 s to import, 1.0 s for the overview, and 1.7 s to check the six demo rules.

## Architecture

```mermaid
flowchart LR
  C[CSV event log] --> A[FastAPI]
  Y[YAML policy] --> A
  A <--> P[(PostgreSQL)]
  W[React and TypeScript] <--> A
```

| Path | Contents |
|---|---|
| `src/process_archaeologist/analysis.py` | SQL for the map, waits and paths |
| `src/process_archaeologist/policy.py` | Rule types and their SQL |
| `src/process_archaeologist/importer.py` | CSV validation and bulk import |
| `src/process_archaeologist/synthetic.py` | Demo log with planted violations |
| `src/process_archaeologist/api.py`, `cli.py` | HTTP API and command line |
| `web/` | Interface |
| `tests/` | Backend tests |

## Use your own log

Upload a UTF-8 CSV with one row per event. You need a case id, an activity and an ISO 8601 time. A person column is optional. Column names can be set in the upload form. Times without a zone are read as UTC.

From the command line:

```bash
process-archaeologist import events.csv --case order_id --time created_at
process-archaeologist check 1 policies/procurement.yaml   # exits with 1 if a rule is broken
```

## Develop

You need Python 3.11+, Node 22 and PostgreSQL.

```bash
createdb archaeologist && createdb archaeologist_test
export DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/archaeologist
export TEST_DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/archaeologist_test

pip install -e ".[dev]"
pytest
LOAD_DEMO=1 uvicorn process_archaeologist.api:app --reload

cd web && npm ci && npm test && npm run dev
```

The tests clear every table in `TEST_DATABASE_URL`, so never point it at data you need.

## Limitations

- There is no login. Run it locally or behind your own access control.
- `within_hours` does not report a case where the end step never came, because the case may still be open.
- `different_people` compares names exactly, so one person with two accounts is missed.
- The interface limits uploads to 20 MB. The command line has no limit.

## Next steps

1. Draft policy rules from a written policy document with an LLM, and measure them against rules written by hand.
2. Read events directly from ERP tables.
3. Add users and roles.

## Licence

MIT. The demo log is generated. The permit log is downloaded only by `scripts/crosscheck.py` and is not stored here. pm4py has its own licence and is needed only for that script.
