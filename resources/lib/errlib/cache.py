# coding: utf-8
"""Small on-disk JSON cache with per-entry expiry.

Entries live in ``<profile>/cache/<sha1(key)>.json``. Expired entries can still be read with
``allow_stale=True`` so the addon keeps working when ERR is unreachable.
"""
from __future__ import absolute_import, unicode_literals

import hashlib
import io
import json
import os
import time

from . import storage
from .log import log

MAX_FILES = 200


def _cache_dir():
    return os.path.join(storage.profile_dir(), "cache")


def _path(key):
    return os.path.join(_cache_dir(), hashlib.sha1(key.encode("utf-8")).hexdigest() + ".json")


def get(key, allow_stale=False):
    """Return the cached value, or None if missing/expired (unless allow_stale)."""
    try:
        with io.open(_path(key), "r", encoding="utf-8") as f:
            entry = json.load(f)
        if allow_stale or entry["expires"] > time.time():
            return entry["value"]
    except (IOError, OSError, ValueError, KeyError, TypeError):
        pass  # missing or corrupt entry: treat as a miss
    return None


def set(key, value, ttl):  # noqa: A001 - mirrors dict-ish API
    """Store value for ttl seconds. Failures are logged, never raised."""
    try:
        storage.write_json(
            _path(key),
            {"expires": time.time() + ttl, "value": value},
            separators=(",", ":"),
        )
        _prune()
    except (IOError, OSError) as error:
        log("Could not write cache: {}".format(error))


def _prune():
    """Keep the cache directory bounded: drop expired entries, then the oldest."""
    directory = _cache_dir()
    try:
        names = [n for n in os.listdir(directory) if n.endswith(".json")]
        if len(names) <= MAX_FILES:
            return
        now = time.time()
        entries = []
        for name in names:
            path = os.path.join(directory, name)
            try:
                with io.open(path, "r", encoding="utf-8") as f:
                    expires = json.load(f)["expires"]
            except (IOError, OSError, ValueError, KeyError):
                expires = 0
            entries.append((expires, path))
        entries.sort()  # soonest-to-expire (or already expired) first
        excess = len(entries) - MAX_FILES
        for expires, path in entries:
            if expires <= now or excess > 0:
                os.remove(path)
                excess -= 1
    except (IOError, OSError):
        pass
