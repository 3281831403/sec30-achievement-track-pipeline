"""Achievement point rollups for one game realm.

Stages hand plain dicts around; these shapes are the frozen contract:

    Record  = {"id": int, "stamp": int, "player": str, "badge": str,
               "kind": str, "delta": int, "points": int}
    Hit     = {"player": str, "total": int}
    Request = {"badge": str, "floor": int, "take": int}

``kind`` is one of :data:`KIND_WEIGHT`.  A claim is worth its step count times
the weight of the activity it came from, plus the low bits of the raw reading
the client attached.

A stage charges the tally it was handed and nothing else: a call without one
bills a throw-away tally, so no total survives between calls and two runs over
one batch read the same.
"""

from __future__ import annotations

__all__ = ["Tally", "KIND_WEIGHT", "__version__"]

__version__ = "2"

KIND_WEIGHT = {"raid": 4, "quest": 2, "craft": 3, "duel": 5}


class Tally:
    """Accumulates abstract work units for one call."""

    __slots__ = ("units",)

    def __init__(self):
        self.units = 0

    def add(self, amount=1):
        amount = int(amount)
        if amount > 0:
            self.units += amount

    def reset(self):
        self.units = 0

    def __repr__(self):  # pragma: no cover - debugging aid
        return "Tally(units=%d)" % self.units
