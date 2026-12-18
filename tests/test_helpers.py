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

    def test_none_is_handled(self):
        assert helpers.strip_tags(None) == ""


class TestConvertTimestamp:
    def test_formats_local_time(self):
        out = helpers.convert_timestamp(0)
        # Timezone dependent, so check the shape only.
        assert len(out) == 19 and out[4] == "-" and out[13] == ":"

    def test_accepts_numeric_string(self):
        assert helpers.convert_timestamp("86400") == helpers.convert_timestamp(86400)

    def test_none_is_handled(self):
        assert helpers.convert_timestamp(None) == ""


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

    def test_skin_default_and_unknown_mean_no_colour(self):
        assert helpers.get_colour(15) is None
        assert helpers.get_colour(99) is None


@pytest.fixture(autouse=True)
def _no_sleep():
    with mock.patch.object(helpers.time, "sleep"):
        yield


class TestDownloadUrl:
    def test_returns_response_and_sets_user_agent(self):
        with mock.patch.object(helpers._session, "get") as get:
            result = helpers.download_url("https://example.test/x")
        assert result is get.return_value
        assert get.call_args[0][0] == "https://example.test/x"
        assert get.call_args[1]["headers"]["User-Agent"] == USER_AGENT

    def test_extra_headers_are_merged(self):
        with mock.patch.object(helpers._session, "get") as get:
            helpers.download_url("https://example.test/x", header=[("X-Foo", "bar")])
        headers = get.call_args[1]["headers"]
        assert headers["X-Foo"] == "bar"
        assert headers["User-Agent"] == USER_AGENT

    def test_sets_timeout_and_checks_status(self):
        with mock.patch.object(helpers._session, "get") as get:
            helpers.download_url("https://example.test/x")
        assert get.call_args[1]["timeout"] == 10
        get.return_value.raise_for_status.assert_called_once()

    def test_http_error_raises_runtime_error(self):
        with mock.patch.object(helpers._session, "get") as get:
            get.return_value.raise_for_status.side_effect = requests.HTTPError("500")
            with pytest.raises(RuntimeError):
                helpers.download_url("https://example.test/x")

    def test_gives_up_after_retries(self):
        with mock.patch.object(helpers._session, "get", side_effect=requests.ConnectionError) as get:
            with pytest.raises(RuntimeError):
                helpers.download_url("https://example.test/x", retries=3)
        assert get.call_count == 3

    def test_failure_raises_runtime_error(self):
        with mock.patch.object(helpers._session, "get", side_effect=requests.ConnectionError):
            with pytest.raises(RuntimeError, match="Could not open URL"):
                helpers.download_url("https://example.test/x")

    def test_transient_failure_is_retried(self):
        ok = mock.Mock()
        with mock.patch.object(helpers._session, "get", side_effect=[requests.ConnectionError, ok]):
            assert helpers.download_url("https://example.test/x") is ok
