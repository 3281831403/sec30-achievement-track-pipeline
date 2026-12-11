"""Request checking and board assembly.

A request is exactly ``{"badge", "floor", "take"}``: a badge slug, the lowest
total that still interests the caller, and an answer bound between one and
fifty.  A refused request is not a search: it moves no counter and warms no
entry.

Assembly walks the badge board, already highest first, keeps every player whose
total is at least the floor, and stops once the bound is filled.
"""

from __future__ import annotations

from . import Tally
from .ingest import _BADGE

FIELDS = ("badge", "floor", "take")
FLOOR_MAX = 9999
TAKE_MAX = 50


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def check(spec):
    """Return ``(ok, reason)`` for a request; never touches any state."""
    if not isinstance(spec, dict):
        return False, "bad_spec"
    if set(spec) != set(FIELDS):
        return False, "bad_fields"
    badge = spec["badge"]
    if not isinstance(badge, str) or not _BADGE.match(badge):
        return False, "bad_badge"
    floor = spec["floor"]
    if not _is_int(floor) or not 0 <= floor <= FLOOR_MAX:
        return False, "bad_floor"
    take = spec["take"]
    if not _is_int(take) or not 1 <= take <= TAKE_MAX:
        return False, "bad_take"
    return True, ""


def run(index, cache, spec, tally=None):
    """Answer an already checked request from the badge board."""
    tally = tally if tally is not None else Tally()
    badge = spec["badge"]
    floor = spec["floor"]
    take = spec["take"]
    key = (badge, floor, take)
    cached = cache.fetch(key)
    if cached is not None:
        return [dict(hit) for hit in cached]
    tally.add(1)
    hits = []
    totals = index["totals"]
    for player in index["boards"].get(badge, ()):
        total = totals[(badge, player)]
        if total < floor:
            continue
        tally.add(1)
        hits.append({"player": player, "total": total})
        if len(hits) >= take:
            break
    cache.store(key, hits)
    return [dict(hit) for hit in hits]
