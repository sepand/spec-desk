"""The weekly report for the office."""

from parking.store import PASSES


def weekly_report():
    return {home: sum(1 for p in PASSES if p["home"] == home) for home in {p["home"] for p in PASSES}}
