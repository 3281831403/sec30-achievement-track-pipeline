"""End to end wiring for one realm sweep.

``build`` turns a batch of raw lines into the state every later call works
against; ``search`` answers one request; ``summarize`` and ``text`` expose the
run summary.  A refused request never reaches the board stage, so it cannot
move a counter or warm the store.
"""

from __future__ import annotations

from . import Tally
from . import cache as cache_mod
from . import index as index_mod
from . import ingest as ingest_mod
from . import query as query_mod
from . import report as report_mod

DEFAULT_CAPACITY = 6


def build(lines, capacity=DEFAULT_CAPACITY, tally=None):
    """Build the state for a batch of raw lines."""
    tally = tally if tally is not None else Tally()
    source = list(lines)
    records, reasons = ingest_mod.read(source, tally)
    index_obj = index_mod.build(records, tally)
    rejected = sum(reasons.values())
    return {
        "capacity": max(0, int(capacity)),
        "records": records,
        "index": index_obj,
        "cache": cache_mod.Cache(capacity),
        "tally": Tally(),
        "stats": {
            "seen": len(source),
            "accepted": len(records),
            "rejected": rejected,
            "reject_reasons": reasons,
            "searches": 0,
            "hits": 0,
        },
    }


def search(state, spec):
    """Answer one request; ``{"ok": bool, "reason": str, "hits": [...]}``."""
    ok, reason = query_mod.check(spec)
    if not ok:
        return {"ok": False, "reason": reason, "hits": []}
    hits = query_mod.run(state["index"], state["cache"], spec, state["tally"])
    state["stats"]["searches"] += 1
    state["stats"]["hits"] += len(hits)
    return {"ok": True, "reason": "", "hits": hits}


def summarize(state):
    """Return the run summary for a state."""
    return report_mod.build(state)


def text(state):
    """Return the rendered run summary for a state."""
    return report_mod.render(report_mod.build(state))
