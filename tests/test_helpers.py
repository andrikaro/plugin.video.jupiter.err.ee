# coding: utf-8
from unittest import mock

import pytest
import requests

from resources.lib.errlib import helpers
from resources.lib.errlib.constants import USER_AGENT


class TestStripTags:
    def test_removes_tags(self):
        assert helpers.strip_tags("<p>Hello <b>world</b></p>") == "Hello world"

    def test_plain_text_untouched(self):
        assert helpers.strip_tags("no tags") == "no tags"

    def test_empty(self):
        assert helpers.strip_tags("") == ""

    @pytest.mark.xfail(strict=True, raises=TypeError, reason="None body crashes (to fix)")
    def test_none_is_handled(self):
        assert helpers.strip_tags(None) == ""


class TestConvertTimestamp:
    def test_formats_local_time(self):
        out = helpers.convert_timestamp(0)
        # Timezone dependent, so check the shape only.
        assert len(out) == 19 and out[4] == "-" and out[13] == ":"

    def test_accepts_numeric_string(self):
        assert helpers.convert_timestamp("86400") == helpers.convert_timestamp(86400)

    @pytest.mark.xfail(strict=True, raises=TypeError, reason="None timestamp crashes (to fix)")
    def test_none_is_handled(self):
        helpers.convert_timestamp(None)


class TestSubtitleLanguage:
    @pytest.mark.parametrize("value,expected", [(0, "ET"), (1, "VA"), (2, "RU"), ("1", "VA")])
    def test_known(self, value, expected):
        assert helpers.get_subtitle_language(value) == expected

    def test_unknown_returns_none(self):
        assert helpers.get_subtitle_language(99) is None


class TestColour:
    @pytest.mark.parametrize("idx,name", [(0, "white"), (7, "blue"), (14, "red"), ("11", "yellow")])
    def test_known(self, idx, name):
        assert helpers.get_colour(idx) == name

    def test_unknown_defaults_to_blue(self):
        assert helpers.get_colour(99) == "blue"


class TestDownloadUrl:
    def test_returns_response_and_sets_user_agent(self):
        with mock.patch.object(helpers.requests, "get") as get:
            result = helpers.download_url("https://example.test/x")
        assert result is get.return_value
        assert get.call_args[0][0] == "https://example.test/x"
        assert get.call_args[1]["headers"]["User-Agent"] == USER_AGENT

    def test_extra_headers_are_merged(self):
        with mock.patch.object(helpers.requests, "get") as get:
            helpers.download_url("https://example.test/x", header=[("X-Foo", "bar")])
        headers = get.call_args[1]["headers"]
        assert headers["X-Foo"] == "bar"
        assert headers["User-Agent"] == USER_AGENT

    def test_failure_raises_runtime_error(self):
        with mock.patch.object(helpers.requests, "get", side_effect=requests.ConnectionError):
            with pytest.raises(RuntimeError, match="Could not open URL"):
                helpers.download_url("https://example.test/x")

    @pytest.mark.xfail(strict=True, reason="retry loop never retries (to fix)")
    def test_transient_failure_is_retried(self):
        ok = mock.Mock()
        with mock.patch.object(helpers.requests, "get", side_effect=[requests.ConnectionError, ok]):
            assert helpers.download_url("https://example.test/x") is ok
