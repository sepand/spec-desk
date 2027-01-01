"""Rules for passes."""

PASS_VALID_HOURS = 24  # a visitor pass stays valid for this long


def is_valid(made_at, now):
    """A pass is valid until its hours are over."""
    return (now - made_at).total_seconds() < PASS_VALID_HOURS * 3600
