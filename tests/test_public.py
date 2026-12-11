"""Public checks for sec30-achievement-track-pipeline.

The batch is generated here, so a failure is reproducible.  Nothing here
measures a budget; these checks pin the contract every counted target rests on:
what a batch reports about itself, what an answer looks like, that an answer
agrees with an independent reading, that a broken line never reaches the
payload, and that the run summary carries every fixed entry.
"""

from __future__ import annotations

import json
import random
import re

from achv import pipeline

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
CAPACITY = 6


def test_batch_counts_clean_and_broken_lines():
    lines = make_lines(11, 46) + bad_rows()
    state = pipeline.build(lines)
    report = pipeline.summarize(state)
    assert report["accepted"] == 46
    assert report["rejected"] == 16
    assert report["records"] == 46
    assert sum(report["reject_reasons"].values()) == 16


def test_answer_shape_and_order():
    lines = make_lines(12, 150)
    records = parse_reference(lines)
    state = pipeline.build(lines)
    badge = busiest(records)
    answer = pipeline.search(state, spec_at(badge, 0, 5))
    assert answer["ok"] is True
    hits = answer["hits"]
    assert isinstance(hits, list) and hits
    for hit in hits:
        assert set(hit) == {"player", "total"}
        assert isinstance(hit["player"], str)
        assert isinstance(hit["total"], int) and not isinstance(hit["total"], bool)
    order = [(-hit["total"], hit["player"]) for hit in hits]
    assert order == sorted(order)
    assert hits == reference_hits(records, spec_at(badge, 0, 5))


def test_answers_follow_independent_reading():
    lines = make_lines(13, 220)
    records = parse_reference(lines)
    state = pipeline.build(lines)
    badges = sorted({row["badge"] for row in records})[:3]
    for badge in badges:
        for floor in (0, 12):
            spec = spec_at(badge, floor, 6)
            assert pipeline.search(state, spec)["hits"] == reference_hits(records, spec), spec


def test_broken_lines_stay_out_of_the_payload():
    good = make_lines(14, 24)
    poison = "1700000000;p-9999;first-blood;raid;3;12;zzzpoison"
    lines = good[:12] + [poison] + good[12:] + bad_rows()
    state = pipeline.build(lines)
    report = pipeline.summarize(state)
    assert report["accepted"] == 24
    assert report["rejected"] == 17
    assert report["records"] == 24
    assert "zzzpoison" not in index_text(state)


def index_text(state):
    from achv import index
    return index.serialize(state["index"]).decode("utf-8", "replace")


def test_summary_column_set():
    lines = make_lines(15, 60)
    state = pipeline.build(lines)
    report = pipeline.summarize(state)
    assert set(report) == {
        "accepted", "rejected", "reject_reasons", "records", "players",
        "searches", "hits", "cache_hits", "cache_misses", "top_badges",
        "version",
    }
    assert report["version"] == "2"
    assert report["accepted"] == 60
    assert isinstance(report["top_badges"], list)
    assert len(report["top_badges"]) <= 3
    rendered = pipeline.text(state)
    assert json.loads(rendered)["accepted"] == 60
