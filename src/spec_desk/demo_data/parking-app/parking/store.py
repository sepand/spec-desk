"""The table of passes."""

PASSES = []


def make_pass(plate, home, day):
    """A resident makes a visitor pass with a plate number and a day."""
    PASSES.append({"plate": plate.upper(), "home": home, "day": day})
    return PASSES[-1]
