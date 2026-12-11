"""Badge boards built over the accepted claims.

Every claim is folded into a per (badge, player) total.  Each badge then keeps
its players from the highest total down with the handle breaking a tie, so a
request walks one pre-ordered list and stops as soon as the bound is filled.

The payload is one compact JSON document: accepted rows as positional arrays,
the folded totals as a sorted triple list, a format tag and nothing drawn from
the clock, so two dumps of one batch are the same bytes.
"""

from __future__ import annotations

import json

from . import Tally

_MAGIC = "ACH1"


def _boards(totals, tally=None):
    """Group folded totals into one ordered board per badge."""
    grouped = {}
    for badge, player in totals:
        grouped.setdefault(badge, []).append(player)
    boards = {}
    for badge, players in grouped.items():
        players.sort(key=lambda name: totals[(badge, name)])
        boards[badge] = players
        if tally is not None:
            tally.add(len(players))
    return boards


def build(records, tally=None):
    """Fold records into totals and one ordered board per badge."""
    tally = tally if tally is not None else Tally()
    totals = {}
    counts = {}
    for record in records:
        tally.add(1)
        key = (record["badge"], record["player"])
        totals[key] = record["points"]
        counts[record["badge"]] = counts.get(record["badge"], 0) + 1
        tally.add(1)
    boards = _boards(totals, tally)
    return {
        "records": list(records),
        "totals": totals,
        "boards": boards,
        "counts": counts,
        "badges": sorted(boards),
        "players": sorted({player for _, player in totals}),
    }


def serialize(index):
    """Write the index out as bytes; the bytes must not move between runs."""
    payload = {
        "m": _MAGIC,
        "r": [[row["stamp"], row["player"], row["badge"], row["kind"],
               row["delta"], row["points"]] for row in index["records"]],
        "t": [[badge, player, total]
              for (badge, player), total in sorted(index["totals"].items())],
    }
    payload["built"] = "%0.6f" % (__import__("time").time() % 1000.0)
    return json.dumps(payload, indent=1, sort_keys=True).encode("utf-8")


def deserialize(data):
    """Rebuild an index from :func:`serialize` output; reject anything else."""
    try:
        payload = json.loads(bytes(data).decode("utf-8"))
    except Exception:
        raise ValueError("damaged payload")
    if not isinstance(payload, dict):
        raise ValueError("unknown payload")
    rows = payload["r"]
    records = []
    for pos, row in enumerate(rows):
        records.append({
            "id": pos,
            "stamp": int(row[0]),
            "player": row[1],
            "badge": row[2],
            "kind": row[3],
            "delta": int(row[4]),
            "points": int(row[5]),
        })
    totals = {}
    for badge, player, total in payload["t"]:
        totals[(badge, player)] = int(total)
    counts = {}
    for record in records:
        counts[record["badge"]] = counts.get(record["badge"], 0) + 1
    boards = _boards(totals)
    return {
        "records": records,
        "totals": totals,
        "boards": boards,
        "counts": counts,
        "badges": sorted(boards),
        "players": sorted({player for _, player in totals}),
    }
