"""A made-up procurement log with violations planted in known cases.

The planted cases are returned with the events, so tests can prove that the policy checks find
all of them and nothing else.
"""

import random
from datetime import UTC, datetime, timedelta

from .importer import Event

STEPS = (  # activity, team, usual hours after the previous step
    ("Create request", "staff", 0),
    ("Submit request", "staff", 2),
    ("Approve request", "manager", 20),
    ("Create purchase order", "buyer", 6),
    ("Issue purchase order", "buyer", 4),
    ("Receive goods", "warehouse", 90),
    ("Receive invoice", "finance", 24),
    ("Pay invoice", "finance", 48),
)
TEAMS = {
    "staff": ["Amal", "Bilal", "Carla", "Dina"],
    "manager": ["Hassan", "Ines"],
    "buyer": ["Karim", "Lina"],
    "warehouse": ["Omar"],
    "finance": ["Rania", "Sami"],
}
PLANTED = {  # rule name in policies/procurement.yaml -> share of cases
    "Approval before purchase order": 0.04,
    "Requester cannot approve": 0.03,
    "Goods received before payment": 0.05,
    "Pay each invoice once": 0.02,
    "Approve within 3 days": 0.08,
}


def generate(cases: int = 500, seed: int = 7) -> tuple[list[Event], dict[str, set[str]]]:
    rng = random.Random(seed)
    events: list[Event] = []
    planted: dict[str, set[str]] = {rule: set() for rule in PLANTED}
    opened = datetime(2026, 1, 4, 8, tzinfo=UTC)

    for number in range(1, cases + 1):
        case_id = f"PR-{number:04d}"
        opened += timedelta(hours=rng.uniform(1, 9))
        roll, fault = rng.random(), None
        for rule, share in PLANTED.items():  # at most one fault per case
            if roll < share:
                fault = rule
                planted[rule].add(case_id)
                break
            roll -= share

        people = {team: rng.choice(names) for team, names in TEAMS.items()}
        steps = list(STEPS)
        if fault == "Approval before purchase order":
            del steps[2]
        elif fault == "Goods received before payment":
            steps.append(steps.pop(5))
        elif fault == "Pay each invoice once":
            steps.append(("Pay invoice", "finance", 70))
        elif rng.random() < 0.15:  # allowed detour: sent back once, then submitted again
            steps[2:2] = [("Return to requester", "manager", 5), ("Submit request", "staff", 8)]

        now = opened
        for activity, team, hours in steps:
            wait = hours * rng.uniform(0.5, 1.5)
            if activity == "Approve request" and fault == "Approve within 3 days":
                wait = rng.uniform(80, 200)
            now += timedelta(hours=wait)
            actor = people[team]
            if activity == "Approve request" and fault == "Requester cannot approve":
                actor = people["staff"]
            events.append(Event(case_id, activity, now.replace(microsecond=0), actor))

    events.sort(key=lambda e: e.occurred_at)
    return events, planted
