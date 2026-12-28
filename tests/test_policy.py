from pathlib import Path

import pytest

from process_archaeologist import policy
from process_archaeologist.importer import store
from process_archaeologist.synthetic import generate

ROOT = Path(__file__).parents[1]


def cases_for(conn, log, rule: str) -> list[str]:
    [result] = policy.check(conn, log, policy.parse(f"rules: [{{name: r, {rule}}}]"))
    return [v["case_id"] for v in result["violations"]]


def test_finds_every_planted_violation_and_nothing_else(conn):
    events, planted = generate(cases=400, seed=11)
    log = store(conn, "demo", events)
    rules = policy.parse((ROOT / "policies/procurement.yaml").read_text())
    found = {
        r["rule"]: {v["case_id"] for v in r["violations"]} for r in policy.check(conn, log, rules)
    }
    assert all(planted.values()), "every kind of violation should be present in the test data"
    assert found == {**planted, "No return after issue": set()}


def test_precedes_requires_the_earlier_step_to_come_first(conn, make_log):
    log = make_log(
        {
            "ok": [("A", None, 0), ("B", None, 1)],
            "wrong-order": [("B", None, 0), ("A", None, 1)],
            "missing": [("B", None, 0)],
            "not-started": [("A", None, 0)],
        }
    )
    assert cases_for(conn, log, "type: precedes, first: A, second: B") == ["missing", "wrong-order"]


def test_not_after(conn, make_log):
    log = make_log(
        {"ok": [("A", None, 0), ("B", None, 1)], "bad": [("B", None, 0), ("A", None, 1)]}
    )
    assert cases_for(conn, log, "type: not_after, activity: A, after: B") == ["bad"]


def test_different_people_ignores_missing_names(conn, make_log):
    log = make_log(
        {
            "ok": [("A", "Ann", 0), ("B", "Bob", 1)],
            "same": [("A", "Ann", 0), ("B", "Ann", 1)],
            "unknown": [("A", None, 0), ("B", None, 1)],
        }
    )
    assert cases_for(conn, log, "type: different_people, first: A, second: B") == ["same"]


def test_within_hours_is_exact_and_ignores_open_cases(conn, make_log):
    log = make_log(
        {
            "on-time": [("A", None, 0), ("B", None, 24)],
            "late": [("A", None, 0), ("B", None, 24.01)],
            "open": [("A", None, 0)],
        }
    )
    assert cases_for(conn, log, "type: within_hours, start: A, end: B, hours: 24") == ["late"]


def test_a_misspelt_activity_is_not_reported_as_a_pass(conn, make_log):
    log = make_log({"c1": [("Approve", None, 0)]})
    rules = policy.parse("rules: [{name: r, type: at_most_once, activity: Aprove}]")
    [result] = policy.check(conn, log, rules)
    assert result["status"] == "not_checked"
    assert result["unknown_activities"] == ["Aprove"]


@pytest.mark.parametrize(
    "text",
    [
        "rules: [",
        "",
        "rules: []",
        "rules: [{name: r, type: nonsense}]",
        "rules: [{name: r, type: at_most_once, activity: A, typo: 1}]",
        "rules: [{name: r, type: within_hours, start: A, end: B, hours: -1}]",
    ],
)
def test_bad_policies_are_rejected(text):
    with pytest.raises(policy.InvalidPolicy):
        policy.parse(text)


def test_activity_names_are_data_not_sql(conn, make_log):
    name = "A'; DROP TABLE events; --"
    log = make_log({"c1": [(name, None, 0), (name, None, 1)]})
    assert cases_for(conn, log, f'type: at_most_once, activity: "{name}"') == ["c1"]
