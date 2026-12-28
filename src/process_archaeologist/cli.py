"""Command line: import a log, load the demo, or check a policy.

process-archaeologist check LOG_ID POLICY exits with status 1 if a rule is violated, so it can
run in a scheduled job.
"""

import argparse
import sys
from pathlib import Path

from . import policy, synthetic
from .analysis import log_exists
from .db import connect, create_schema
from .importer import Columns, InvalidLog, read_csv, store


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="process-archaeologist")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="load the demo procurement log")
    load = commands.add_parser("import", help="import a CSV event log")
    load.add_argument("file", type=Path)
    load.add_argument("--case", default="case_id")
    load.add_argument("--activity", default="activity")
    load.add_argument("--time", default="timestamp")
    load.add_argument("--actor", default="actor")
    verify = commands.add_parser("check", help="check a log against a policy")
    verify.add_argument("log_id", type=int)
    verify.add_argument("policy", type=Path)
    args = parser.parse_args(argv)

    try:
        with connect() as conn:
            create_schema(conn)
            if args.command == "demo":
                print("Log id:", store(conn, "Demo procurement log", synthetic.generate()[0]))
                return 0
            if args.command == "import":
                columns = Columns(args.case, args.activity, args.time, args.actor)
                with args.file.open(encoding="utf-8-sig", newline="") as file:
                    print("Log id:", store(conn, args.file.name, read_csv(file, columns)))
                return 0
            if not log_exists(conn, args.log_id):
                print("Log not found", file=sys.stderr)
                return 2
            results = policy.check(
                conn, args.log_id, policy.parse(args.policy.read_text(encoding="utf-8"))
            )
    except (InvalidLog, policy.InvalidPolicy) as error:
        print(error, file=sys.stderr)
        return 2
    for r in results:
        print(f"{r['status']:<12} {r['rule']} ({len(r['violations'])} cases)")
        if r["unknown_activities"]:
            print(f"{'':<12} Not in the log: {', '.join(r['unknown_activities'])}")
    return 1 if any(r["status"] == "violated" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
