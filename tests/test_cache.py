# coding: utf-8
import os
from unittest import mock

import pytest
import requests

from resources.lib.errlib import cache, helpers


@pytest.fixture
def clock(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(cache.time, "time", lambda: now[0])
    return now


class TestCache:
    def test_roundtrip(self):
        cache.set("k", {"a": [1, "õ"]}, 60)
        assert cache.get("k") == {"a": [1, "õ"]}

    def test_miss(self):
        assert cache.get("nope") is None

    def test_expiry_and_stale(self, clock):
        cache.set("k", {"v": 1}, 60)
        clock[0] += 61
        assert cache.get("k") is None
        assert cache.get("k", allow_stale=True) == {"v": 1}

    def test_corrupt_entry_is_a_miss(self):
        cache.set("k", {"v": 1}, 60)
        with open(cache._path("k"), "w") as f:
            f.write("{garbage")
        assert cache.get("k") is None
        assert cache.get("k", allow_stale=True) is None

    def test_no_temp_files_left(self):
        cache.set("k", {"v": 1}, 60)
        assert all(n.endswith(".json") for n in os.listdir(cache._cache_dir()))

    def test_prune_drops_expired_then_oldest(self, clock, monkeypatch):
        monkeypatch.setattr(cache, "MAX_FILES", 3)
        cache.set("old", 1, 10)
        for i in range(3):
            clock[0] += 1
            cache.set("k%d" % i, i, 1000 + i)
        clock[0] += 100  # "old" has expired by now
        cache.set("last", 9, 5000)
        remaining = {k for k in ("old", "k0", "k1", "k2", "last") if cache.get(k, allow_stale=True) is not None}
        assert "old" not in remaining and "last" in remaining
        assert len(os.listdir(cache._cache_dir())) <= 3

    def test_write_failure_is_not_fatal(self, monkeypatch):
        monkeypatch.setattr(cache.storage, "write_json", mock.Mock(side_effect=OSError("disk full")))
        cache.set("k", 1, 60)  # must not raise


def response(payload, cache_control=None):
    r = mock.Mock()
    r.json.return_value = payload
    r.headers = {"Cache-Control": cache_control} if cache_control else {}
    return r


class TestGetJson:
    URL = "https://example.test/x"

    def test_second_call_is_served_from_cache(self):
        with mock.patch.object(helpers._session, "get", return_value=response({"a": 1}, "public, max-age=600")) as get:
            assert helpers.get_json(self.URL) == {"a": 1}
            assert helpers.get_json(self.URL) == {"a": 1}
        assert get.call_count == 1

    def test_max_age_is_respected(self, clock):
        with mock.patch.object(helpers._session, "get", return_value=response({"a": 1}, "max-age=30")) as get:
            helpers.get_json(self.URL)
            clock[0] += 29
            helpers.get_json(self.URL)
            assert get.call_count == 1
            clock[0] += 2
            helpers.get_json(self.URL)
            assert get.call_count == 2

    def test_missing_header_uses_default_ttl(self, clock):
        with mock.patch.object(helpers._session, "get", return_value=response({"a": 1})) as get:
            helpers.get_json(self.URL)
            clock[0] += helpers.DEFAULT_TTL - 1
            helpers.get_json(self.URL)
        assert get.call_count == 1

    def test_ttl_override_and_zero_disables_caching(self):
        with mock.patch.object(helpers._session, "get", return_value=response({"a": 1}, "max-age=600")) as get:
            helpers.get_json(self.URL, ttl=0)
            helpers.get_json(self.URL, ttl=0)
        assert get.call_count == 2

    def test_should_cache_false_skips_store(self):
        with mock.patch.object(helpers._session, "get", return_value=response({"jwt": "x"}, "max-age=600")) as get:
            helpers.get_json(self.URL, should_cache=lambda d: not d["jwt"])
            helpers.get_json(self.URL, should_cache=lambda d: not d["jwt"])
        assert get.call_count == 2

    def test_stale_copy_used_when_network_fails(self, clock):
        with mock.patch.object(helpers._session, "get", return_value=response({"a": 1}, "max-age=10")):
            helpers.get_json(self.URL)
        clock[0] += 3600
        with mock.patch.object(helpers._session, "get", side_effect=requests.ConnectionError), \
                mock.patch.object(helpers.time, "sleep"):
            assert helpers.get_json(self.URL) == {"a": 1}

    def test_error_without_stale_copy_propagates(self):
        with mock.patch.object(helpers._session, "get", side_effect=requests.ConnectionError), \
                mock.patch.object(helpers.time, "sleep"):
            with pytest.raises(RuntimeError):
                helpers.get_json(self.URL)

    def test_invalid_json_falls_back_or_raises(self):
        bad = response(None)
        bad.json.side_effect = ValueError("bad json")
        with mock.patch.object(helpers._session, "get", return_value=bad):
            with pytest.raises(ValueError):
                helpers.get_json(self.URL)


def test_drm_content_pages_are_not_cached(api):
    from resources.lib.errlib.content import Content

    from .conftest import load_fixture

    payload = load_fixture("content_movie.json")
    payload["data"]["mainContent"]["medias"][0]["jwt"] = "SECRET.TOKEN"
    calls = []

    def fake_get(url, **kw):
        calls.append(url)
        r = response(payload, "max-age=120")
        return r

    with mock.patch.object(helpers._session, "get", fake_get):
        Content(1)
        Content(1)
    assert len(calls) == 2


def test_normal_content_pages_are_cached():
    from resources.lib.errlib.content import Content

    from .conftest import load_fixture

    calls = []

    def fake_get(url, **kw):
        calls.append(url)
        return response(load_fixture("content_movie.json"), "max-age=120")

    with mock.patch.object(helpers._session, "get", fake_get):
        Content(1)
        Content(1)
    assert len(calls) == 1
