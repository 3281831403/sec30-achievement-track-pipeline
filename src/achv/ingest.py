"""Intake for achievement claims.

One claim is one semicolon separated line::

    stamp;player;badge;kind;delta;raw

The stamp is a ten digit epoch reading, the player a handle such as ``p-4821``,
the badge a short slug, the kind one of the four tracked activities, the delta
the number of steps the claim covers and the raw the reading the client sent
with it.

A claim is taken whole or refused under the code of the first rule it broke.
The handle is folded to lower case on the way in, because clients differ in how
they spell it and one player must not split into two boards.
"""

from __future__ import annotations

import re

from . import KIND_WEIGHT, Tally

STAMP_LO = 1600000000
STAMP_HI = 1900000000
DELTA_MAX = 99
RAW_MAX = 999

_PLAYER = re.compile(r"p-[0-9]{3,6}\Z")
_BADGE = re.compile(r"[a-z][a-z0-9-]{2,19}\Z")


def points_for(kind, delta, raw):
    """Points one accepted claim is worth: steps times weight plus raw low bits."""
    return delta * KIND_WEIGHT[kind] + (raw % 7)


def read(lines, tally=None):
    """Turn raw lines into accepted records; returns ``(records, reasons)``."""
    tally = tally if tally is not None else Tally()
    records = []
    reasons = {}
    for line in lines:
        tally.add(1)
        record, code = judge(line)
        if record is None:
            reasons[code] = reasons.get(code, 0) + 1
            continue
        tally.add(1)
        record["id"] = len(records)
        records.append(record)
    return records, reasons


def judge(line):
    """Read one line; ``(record, "")`` or ``(None, code)``."""
    parts = line.strip().split(";")
    if len(parts) != 6:
        return None, "bad_fields"
    stamp_text, player, badge, kind, delta_text, raw_text = [part.strip() for part in parts]
    if len(stamp_text) != 10 or not stamp_text.isdigit():
        return None, "bad_stamp"
    stamp = int(stamp_text)
    if not STAMP_LO <= stamp <= STAMP_HI:
        return None, "bad_stamp"
    player = player.lower()
    if not _PLAYER.match(player):
        return None, "bad_player"
    if not _BADGE.match(badge):
        return None, "bad_badge"
    if kind not in KIND_WEIGHT:
        return None, "bad_kind"
    if not delta_text.isdigit():
        return None, "bad_delta"
    delta = int(delta_text)
    if not 1 <= delta <= DELTA_MAX:
        return None, "bad_delta"
    if not raw_text.isdigit():
        return None, "bad_points"
    raw = int(raw_text)
    if not 0 <= raw <= RAW_MAX:
        return None, "bad_points"
    return {
        "stamp": stamp,
        "player": player,
        "badge": badge,
        "kind": kind,
        "delta": delta,
        "points": points_for(kind, delta, raw),
    }, ""
