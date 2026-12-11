"""Print the current value of every counted target next to its threshold.

Run from the repository root::

    python tools/bench.py

The batch is generated here, so the numbers move only when the implementation
moves.  Each line is one target: current value, comparison, threshold, verdict.
The last line repeats the readings in machine readable form.
"""

from __future__ import annotations

import gc
import json
import random
import re
import sys
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from achv import Tally, index, pipeline  # noqa: E402

KIND_WEIGHT = {"raid": 4, "quest": 2, "craft": 3, "duel": 5}
BADGES = ("first-blood", "deep-delve", "guild-run", "night-raid", "iron-chef", "arena-ace")
PLAYERS = tuple("p-%04d" % n for n in (117, 204, 318, 402, 511, 623, 700, 815))
KINDS = ("raid", "quest", "craft", "duel")
FLOORS = (0, 6, 18, 30)

_PLAYER = re.compile(r"p-[0-9]{3,6}\Z")
_BADGE = re.compile(r"[a-z][a-z0-9-]{2,19}\Z")


def points(kind, delta, raw):
    return delta * KIND_WEIGHT[kind] + (raw % 7)


def make_lines(seed, n):
    """Deterministic batch of well formed claims."""
    rng = random.Random(seed)
    stamp = 1700000000
    out = []
    for _ in range(n):
        stamp += rng.randint(1, 4)
        player = rng.choice(PLAYERS)
        if rng.random() < 0.08:
            player = player.upper()
        out.append("%d;%s;%s;%s;%d;%d" % (
            stamp, player, rng.choice(BADGES), rng.choice(KINDS),
            rng.randint(1, 9), rng.randint(0, 999)))
    return out


def bad_rows():
    """Sixteen broken lines across the seven refusal codes."""
    s = "1700000000"
    p = "p-4821"
    b = "first-blood"
    return [
        "no-semicolons-here",
        "%s;%s;%s;raid;3" % (s, p, b),
        "%s;%s;%s;raid;3;12;9" % (s, p, b),
        "17000000;%s;%s;raid;3;12" % (p, b),
        "1950000000;%s;%s;raid;3;12" % (p, b),
        "17000000x0;%s;%s;raid;3;12" % (p, b),
        "%s;player-1;%s;raid;3;12" % (s, b),
        "%s;p-12;%s;raid;3;12" % (s, b),
        "%s;%s;First-Blood;raid;3;12" % (s, p),
        "%s;%s;x;raid;3;12" % (s, p),
        "%s;%s;first_blood;raid;3;12" % (s, p),
        "%s;%s;%s;RAID;3;12" % (s, p, b),
        "%s;%s;%s;trade;3;12" % (s, p, b),
        "%s;%s;%s;raid;0;12" % (s, p, b),
        "%s;%s;%s;raid;100;12" % (s, p, b),
        "%s;%s;%s;raid;3;1000" % (s, p, b),
    ]


BAD_CODES = ("bad_fields", "bad_fields", "bad_fields", "bad_stamp", "bad_stamp",
             "bad_stamp", "bad_player", "bad_player", "bad_badge", "bad_badge",
             "bad_badge", "bad_kind", "bad_kind", "bad_delta", "bad_delta",
             "bad_points")


def batch_with_rejects(seed, total, bad):
    good = make_lines(seed, total - bad)
    half = len(good) // 2
    noisy = [row for row, _ in (list(zip(bad_rows(), BAD_CODES)) * (bad // 16 + 1))[:bad]]
    return good[:half] + noisy + good[half:]


def parse_reference(lines):
    """Independent reading of a batch, used as ground truth."""
    records = []
    for line in lines:
        parts = line.strip().split(";")
        if len(parts) != 6:
            continue
        stamp_text, player, badge, kind, delta_text, raw_text = [p.strip() for p in parts]
        if len(stamp_text) != 10 or not stamp_text.isdigit():
            continue
        stamp = int(stamp_text)
        if not 1600000000 <= stamp <= 1900000000:
            continue
        player = player.lower()
        if not _PLAYER.match(player):
            continue
        if not _BADGE.match(badge):
            continue
        if kind not in KIND_WEIGHT:
            continue
        if not delta_text.isdigit():
            continue
        delta = int(delta_text)
        if not 1 <= delta <= 99:
            continue
        if not raw_text.isdigit():
            continue
        raw = int(raw_text)
        if not 0 <= raw <= 999:
            continue
        records.append({
            "id": len(records), "stamp": stamp, "player": player, "badge": badge,
            "kind": kind, "delta": delta, "points": points(kind, delta, raw),
        })
    return records


def reference_totals(records):
    totals = {}
    for row in records:
        key = (row["badge"], row["player"])
        totals[key] = totals.get(key, 0) + row["points"]
    return totals


def reference_hits(records, spec):
    totals = reference_totals(records)
    badge = spec["badge"]
    hits = [{"player": player, "total": total}
            for (name, player), total in totals.items()
            if name == badge and total >= spec["floor"]]
    hits.sort(key=lambda hit: (-hit["total"], hit["player"]))
    return hits[: spec["take"]]


def spec_at(badge, floor, take):
    return {"badge": badge, "floor": floor, "take": take}


def make_specs(seed, n, take=5):
    rng = random.Random(seed)
    return [spec_at(rng.choice(BADGES), rng.choice(FLOORS), take) for _ in range(n)]


def busiest(records):
    counts = {}
    for row in records:
        counts[row["badge"]] = counts.get(row["badge"], 0) + 1
    return max(sorted(counts, key=repr), key=lambda name: counts[name])


def f1(got, want):
    got_ids = {(hit["player"], hit["total"]) for hit in got}
    want_ids = {(hit["player"], hit["total"]) for hit in want}
    if not want_ids:
        return 1.0 if not got_ids else 0.0
    if not got_ids:
        return 0.0
    common = len(got_ids & want_ids)
    if not common:
        return 0.0
    return 2 * common / (len(got_ids) + len(want_ids))


BAD_SPECS = [
    "not a request",
    None,
    17,
    {},
    {"badge": BADGES[0], "floor": 0},
    {"badge": BADGES[0], "floor": 0, "take": 5, "extra": 1},
    {"badge": "", "floor": 0, "take": 5},
    {"badge": "First-Blood", "floor": 0, "take": 5},
    {"badge": BADGES[0], "floor": -1, "take": 5},
    {"badge": BADGES[0], "floor": 10000, "take": 5},
    {"badge": BADGES[0], "floor": True, "take": 5},
    {"badge": BADGES[0], "floor": 0, "take": 0},
    {"badge": BADGES[0], "floor": 0, "take": 51},
    {"badge": BADGES[0], "floor": 0, "take": True},
    {"badge": 7, "floor": 0, "take": 5},
    {"badge": BADGES[0], "floor": "0", "take": 5},
]


CORPUS = 400
BAD = 16
QUERIES = 34
CAPACITY = 6
LARGE_CORPUS = 4000
LARGE_BAD = 160
LARGE_QUERIES = 340

THRESH = {'ACC_MIN': 0.95, 'SEARCH_MAX': 158, 'SEARCH_ONE_MAX': 55, 'MISS_MAX': 3, 'WARM_MAX': 0.05, 'BYTES_MAX': 20309, 'INTAKE_MAX': 1680, 'LARGE_SEARCH_MAX': 1701, 'LARGE_BYTES_MAX': 190988, 'LARGE_PEAK': 2846280}


def overlap(got, want):
    left = {(hit["player"], hit["total"]) for hit in got}
    right = {(hit["player"], hit["total"]) for hit in want}
    if not right:
        return 1.0 if not left else 0.0
    if not left:
        return 0.0
    common = len(left & right)
    return 0.0 if not common else 2 * common / (len(left) + len(right))


def measure():
    rows = []
    lines = batch_with_rejects(41, CORPUS, BAD)
    records = parse_reference(lines)

    intake = Tally()
    state = pipeline.build(lines, capacity=CAPACITY, tally=intake)
    report = pipeline.summarize(state)
    rows.append(("intake units", intake.units, "<=", THRESH["INTAKE_MAX"]))
    rows.append(("accepted", report["accepted"], "==", CORPUS - BAD))
    rows.append(("rejected", report["rejected"], "==", BAD))
    rows.append(("payload bytes", len(index.serialize(state["index"])), "<=", THRESH["BYTES_MAX"]))

    asked = pipeline.build(lines, capacity=CAPACITY)
    scores = []
    for spec in make_specs(101, QUERIES):
        scores.append(overlap(pipeline.search(asked, spec)["hits"],
                              reference_hits(records, spec)))
    rows.append(("mean overlap", round(sum(scores) / len(scores), 4), ">=", THRESH["ACC_MIN"]))
    rows.append(("search units", asked["tally"].units, "<=", THRESH["SEARCH_MAX"]))

    one = pipeline.build(lines, capacity=CAPACITY)
    for spec in make_specs(102, QUERIES, take=1):
        pipeline.search(one, spec)
    rows.append(("take1 units", one["tally"].units, "<=", THRESH["SEARCH_ONE_MAX"]))

    warm = pipeline.build(lines, capacity=CAPACITY)
    hot = [spec_at(BADGES[i % 5], FLOORS[i % 4], 5) for i in range(5)]
    before = warm["tally"].units
    first = [pipeline.search(warm, spec)["hits"] for spec in hot]
    first_cost = warm["tally"].units - before
    before = warm["tally"].units
    second = [pipeline.search(warm, spec)["hits"] for spec in hot]
    second_cost = warm["tally"].units - before
    ratio = 0.0 if not first_cost else second_cost / first_cost
    rows.append(("warm ratio", round(ratio, 4), "<=", THRESH["WARM_MAX"]))
    rows.append(("warm identical", 1 if first == second else 0, "==", 1))

    big_lines = batch_with_rejects(71, LARGE_CORPUS, LARGE_BAD)
    big_records = parse_reference(big_lines)
    big = pipeline.build(big_lines, capacity=CAPACITY)
    big_scores = []
    for spec in make_specs(201, LARGE_QUERIES):
        big_scores.append(overlap(pipeline.search(big, spec)["hits"],
                                  reference_hits(big_records, spec)))
    rows.append(("tenfold overlap", round(sum(big_scores) / len(big_scores), 4),
                 ">=", THRESH["ACC_MIN"]))
    rows.append(("tenfold units", big["tally"].units, "<=", THRESH["LARGE_SEARCH_MAX"]))

    gc.collect()
    tracemalloc.start()
    heavy = pipeline.build(big_lines, capacity=CAPACITY)
    payload = index.serialize(heavy["index"])
    for spec in make_specs(202, 120):
        pipeline.search(heavy, spec)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    rows.append(("tenfold payload", len(payload), "<=", THRESH["LARGE_BYTES_MAX"]))
    rows.append(("tenfold peak", peak, "<=", THRESH["LARGE_PEAK"]))

    faulty = pipeline.build(bad_rows(), capacity=CAPACITY)
    broken = pipeline.summarize(faulty)
    rows.append(("faulty refused", broken["rejected"], "==", 16))

    probe = pipeline.build(make_lines(22, 80), capacity=CAPACITY)
    leaked = 0
    for spec in BAD_SPECS[:12]:
        try:
            if pipeline.search(probe, spec).get("ok"):
                leaked += 1
        except Exception:
            leaked += 1
    rows.append(("invalid accepted", leaked, "==", 0))

    one = pipeline.build(lines, capacity=CAPACITY)
    two = pipeline.build(lines, capacity=CAPACITY)
    rows.append(("same payload", 1 if index.serialize(one["index"]) == index.serialize(two["index"]) else 0, "==", 1))
    rows.append(("same summary", 1 if pipeline.text(one) == pipeline.text(two) else 0, "==", 1))
    rows.append(("summary keys", len(pipeline.summarize(one)), "==", 11))
    return rows


def main():
    print("%-20s %14s   %-12s %s" % ("target", "value", "threshold", "verdict"))
    failures = 0
    try:
        measured = measure()
    except Exception as exc:  # pragma: no cover - the shipped build can raise
        print("measurement failed: %r" % (exc,))
        return 1
    metrics = {}
    for name, value, op, limit in measured:
        if op == "<=":
            ok = value <= limit
        elif op == ">=":
            ok = value >= limit
        else:
            ok = value == limit
        failures += 0 if ok else 1
        metrics[name] = value
        print("%-20s %14s   %-12s %s" % (name, value, op + " " + str(limit),
                                         "PASS" if ok else "FAIL"))
    print("\n%d/%d targets met" % (len(measured) - failures, len(measured)))
    print("METRICS " + json.dumps(metrics, sort_keys=True))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
