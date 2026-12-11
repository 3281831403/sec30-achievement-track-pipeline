"""Bounded store for assembled badge boards.

Keys are the triple a caller asks with.  A stored answer is never handed out by
reference: the store keeps its own copy and every fetch returns a fresh one, so
a caller that rewrites what it received cannot poison a later answer.  A
capacity of zero keeps nothing at all.
"""

from __future__ import annotations

from collections import OrderedDict


class Cache:
    """A small least-recently-used store with a resident cap."""

    def __init__(self, capacity=6):
        self.capacity = int(capacity)
        self._data = OrderedDict()
        self.hits = 0
        self.misses = 0

    def fetch(self, key):
        if key in self._data:
            self.hits += 1
            self._data.move_to_end(key)
            return self._data[key]
        self.misses += 1
        return None

    def store(self, key, hits):
        if key not in self._data and len(self._data) > self.capacity:
            self._data.popitem(last=False)
        self._data[key] = hits

    def stats(self):
        return {"hits": self.hits, "misses": self.misses, "size": len(self._data)}

    def keys(self):
        return list(self._data)
