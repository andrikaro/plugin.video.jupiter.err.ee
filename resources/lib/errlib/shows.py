# coding: utf-8
"""The "Saated A-Ü" index: every show/series/movie of a section, grouped by first letter.

The API has no pagination (``limit``/``offset``/``page`` are ignored): ``getSeriesData`` always
returns the whole list - about 3300 items / 2 MB for video, 15 s when ERR's CDN is cold. So we
download it once, keep only the three fields we need, cache that small list for an hour and
paginate client-side by first letter.
"""
from __future__ import absolute_import, unicode_literals

import unicodedata

from . import cache
from .constants import ERR_API_BASEURL, ERR_API_VERSION
from .helpers import download_url

CACHE_TTL = 3600  # the raw response is only cacheable for 10 min, but a cold fetch is slow
TIMEOUT = 90  # seconds; the uncached full list is slow
DIGITS = "0-9"
OTHER = "#"
# Estonian alphabet order (Õ Ä Ö Ü come after W; Š Z Ž sit between S and T)
ALPHABET = "ABCDEFGHIJKLMNOPQRSŠZŽTUVWÕÄÖÜXY"
BUCKET_ORDER = [DIGITS] + list(ALPHABET) + [OTHER]


def bucket_for(heading):
    """Letter bucket for a title: first letter/digit, ignoring quotes etc. ("Laine" -> L)."""
    for char in heading:
        if not char.isalnum():
            continue
        if char.isdigit():
            return DIGITS
        char = char.upper()
        if char in ALPHABET:
            return char
        base = unicodedata.normalize("NFD", char)[0]  # É -> E
        return base if base in ALPHABET else OTHER
    return OTHER


def _reduce(raw_items):
    """Keep id/heading/image, drop duplicates and untitled entries, sort by title."""
    seen = set()
    shows = []
    for item in raw_items:
        show_id, heading = item.get("id"), item.get("heading")
        if not heading or show_id in seen:
            continue
        seen.add(show_id)
        photos = item.get("photos") or [{}]
        shows.append(
            {"id": show_id, "heading": heading, "image": photos[0].get("photoUrlOriginal")}
        )
    shows.sort(key=lambda show: show["heading"].lower())
    return shows


def load_shows(show_type):
    """All shows of a type (e.g. "video"), as a sorted list of dicts."""
    key = "shows:" + show_type
    cached = cache.get(key)
    if cached is not None:
        return cached
    url = "{}{}/series/getSeriesData?type={}".format(ERR_API_BASEURL, ERR_API_VERSION, show_type)
    try:
        shows = _reduce(download_url(url, timeout=TIMEOUT).json()["data"]["items"])
    except (RuntimeError, ValueError, KeyError, TypeError):
        stale = cache.get(key, allow_stale=True)
        if stale is None:
            raise
        return stale
    cache.set(key, shows, CACHE_TTL)
    return shows


def letters(shows):
    """[(bucket, count)] for the non-empty buckets, in Estonian alphabet order."""
    counts = {}
    for show in shows:
        bucket = bucket_for(show["heading"])
        counts[bucket] = counts.get(bucket, 0) + 1
    return [(b, counts[b]) for b in BUCKET_ORDER if b in counts]


def shows_for(shows, bucket):
    return [show for show in shows if bucket_for(show["heading"]) == bucket]
