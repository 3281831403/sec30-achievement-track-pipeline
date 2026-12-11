"""Run summary."""

from __future__ import annotations

import json

FIELDS = ("accepted", "rejected", "reject_reasons", "records", "players",
          "searches", "hits", "cache_hits", "cache_misses", "top_badges", "version")

TOP_N = 3

VERSION = "2"


def build(state):
    """Collect the counters for one run; nothing here is drawn from the clock."""
    stats = state["stats"]
    counts = state["index"]["counts"]
    top = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:TOP_N]
    return {
        "accepted": int(stats.get("accepted", 0)),
        "rejected": int(stats.get("rejected", 0)),
        "reject_reasons": {
            code: int(count)
            for code, count in sorted(stats.get("reject_reasons", {}).items())
        },
        "records": len(state["records"]),
        "players": len(state["index"]["players"]),
        "searches": int(stats.get("searches", 0)),
        "hits": int(stats.get("hits", 0)),
        "cache_hits": int(state["cache"].hits),
        "cache_misses": int(state["cache"].misses),
        "top_badges": [badge for badge, _ in top],
        "version": VERSION,
    }


def render(report):
    """Render a summary as text."""
    return json.dumps(report, indent=1, sort_keys=True)
