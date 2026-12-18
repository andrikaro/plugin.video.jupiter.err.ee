# coding: utf-8
import json
import os
import sys
from unittest import mock

import pytest

from resources.lib.errlib import search_history
from resources.lib.errlib.search_history import SearchHistory


@pytest.fixture
def profile(tmp_path):
    """Point the addon profile dir at a temp directory."""
    path = str(tmp_path / "profile") + os.sep
    sys.modules["xbmcaddon"].Addon.return_value.getAddonInfo.return_value = path
    # search_history imported the stub modules at import time; make sure it sees ours.
    search_history.xbmcvfs = sys.modules["xbmcvfs"]
    search_history.xbmcaddon = sys.modules["xbmcaddon"]
    yield path
    sys.modules["xbmcaddon"].Addon.return_value.getAddonInfo.return_value = "/nonexistent/addon"


def queries(h):
    return [e["query"] for e in h.get_history()]


def test_starts_empty(profile):
    assert SearchHistory().get_history() == []


def test_add_and_persist(profile):
    h = SearchHistory()
    h.add_entry("kodu")
    assert queries(SearchHistory()) == ["kodu"]  # reloaded from disk
    with open(os.path.join(profile, "search_history.json"), encoding="utf-8") as f:
        data = json.load(f)
    assert data["version"] == 1
    assert data["entries"][0]["query"] == "kodu"


def test_most_recent_first(profile):
    h = SearchHistory()
    with mock.patch.object(search_history.time, "time", side_effect=[100, 200, 300]):
        for q in ("a", "b", "c"):
            h.add_entry(q)
    assert queries(h) == ["c", "b", "a"]


def test_duplicates_are_case_insensitive_and_move_to_top(profile):
    h = SearchHistory()
    with mock.patch.object(search_history.time, "time", side_effect=[1, 2, 3]):
        h.add_entry("Kodu")
        h.add_entry("auto")
        h.add_entry("kODU")
    assert queries(h) == ["kODU", "auto"]


@pytest.mark.parametrize("blank", ["", "   ", None])
def test_blank_ignored(profile, blank):
    h = SearchHistory()
    h.add_entry(blank)
    assert h.get_history() == []
    assert not os.path.exists(h.history_file)


def test_query_is_stripped_and_truncated(profile):
    h = SearchHistory()
    h.add_entry("  hello  ")
    h.add_entry("x" * 600)
    q = queries(h)
    assert "hello" in q
    assert max(len(s) for s in q) == 500


def test_limit_is_20(profile):
    h = SearchHistory()
    with mock.patch.object(search_history.time, "time", side_effect=range(1, 100)):
        for i in range(25):
            h.add_entry("q%d" % i)
    got = queries(h)
    assert len(got) == 20
    assert got[0] == "q24" and got[-1] == "q5"


def test_remove_entry_is_case_insensitive(profile):
    h = SearchHistory()
    h.add_entry("Kodu")
    h.add_entry("auto")
    h.remove_entry("KODU")
    assert queries(SearchHistory()) == ["auto"]


def test_remove_missing_entry_is_noop(profile):
    h = SearchHistory()
    h.add_entry("a")
    h.remove_entry("zzz")
    assert queries(h) == ["a"]


def test_clear_deletes_file(profile):
    h = SearchHistory()
    h.add_entry("a")
    assert os.path.exists(h.history_file)
    h.clear()
    assert h.get_history() == []
    assert not os.path.exists(h.history_file)


def test_unicode_roundtrip(profile):
    SearchHistory().add_entry("Eesti film õäöü")
    assert queries(SearchHistory()) == ["Eesti film õäöü"]


def test_corrupt_file_is_discarded(profile):
    os.makedirs(profile)
    path = os.path.join(profile, "search_history.json")
    with open(path, "w") as f:
        f.write("{not json")
    h = SearchHistory()
    assert h.get_history() == []
    assert not os.path.exists(path)


def test_unexpected_json_shape_gives_empty_history(profile):
    os.makedirs(profile)
    with open(os.path.join(profile, "search_history.json"), "w") as f:
        json.dump(["a", "b"], f)
    assert SearchHistory().get_history() == []


def test_get_history_hides_internal_fields(profile):
    h = SearchHistory()
    h.add_entry("a")
    assert set(h.get_history()[0]) == {"query", "timestamp"}


def test_save_leaves_no_temp_file(profile):
    h = SearchHistory()
    h.add_entry("a")
    assert os.listdir(profile) == ["search_history.json"]


def test_entry_without_timestamp_is_tolerated(profile):
    os.makedirs(profile)
    with open(os.path.join(profile, "search_history.json"), "w") as f:
        json.dump({"version": 1, "entries": [{"query": "old"}]}, f)
    assert SearchHistory().get_history() == [{"query": "old", "timestamp": 0}]
