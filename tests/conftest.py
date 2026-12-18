# coding: utf-8
"""Test setup: stub out the Kodi Python modules so the addon imports outside Kodi."""
import io
import json
import os
import sys
from unittest import mock

import pytest

# Kodi modules must be in sys.modules *before* anything imports addon/errlib.
_KODI_MODULES = ("xbmc", "xbmcgui", "xbmcaddon", "xbmcplugin", "xbmcvfs", "inputstreamhelper")


def _install_kodi_stubs():
    for name in _KODI_MODULES:
        sys.modules[name] = mock.MagicMock(name=name)

    xbmc = sys.modules["xbmc"]
    xbmc.getInfoLabel.return_value = "20.2 (20.2.0) Git:20231201"
    xbmc.LOGINFO = 1
    xbmc.LOGWARNING = 2

    addon = sys.modules["xbmcaddon"].Addon.return_value
    addon.getLocalizedString.side_effect = lambda string_id: "str%d" % string_id
    addon.getAddonInfo.return_value = "/nonexistent/addon"
    bool_settings = {"enableImages": "true", "isa": "true", "subtitles": "true"}
    addon.getSetting.side_effect = lambda key: bool_settings.get(key, "0")  # enums default to 0

    sys.modules["xbmcvfs"].translatePath.side_effect = lambda p: p

    # NOTE: a stub for ListItem keeps what the addon passes to it for assertions.
    sys.modules["xbmcgui"].ListItem.side_effect = lambda label="", **kw: mock.MagicMock(label=label)


_install_kodi_stubs()
sys.argv = ["plugin://plugin.video.jupiter.err.ee/", "1", ""]


@pytest.fixture(autouse=True)
def _reset_kodi_stubs():
    """Clear call history between tests (stub return values are kept)."""
    yield
    for name in ("xbmc", "xbmcgui", "xbmcplugin"):
        sys.modules[name].reset_mock()


@pytest.fixture(autouse=True)
def _isolated_profile(tmp_path, monkeypatch):
    """Every test gets its own empty cache dir; nothing touches the real profile."""
    from resources.lib.errlib import storage

    monkeypatch.setattr(storage, "profile_dir", lambda: str(tmp_path / "profile") + os.sep)


@pytest.fixture
def fake_response():
    """Build an object that looks like requests.Response for .json()."""

    def make(payload):
        resp = mock.Mock()
        resp.json.return_value = payload
        return resp

    return make


FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")


def load_fixture(name):
    with io.open(os.path.join(FIXTURES, name), encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture
def api(monkeypatch):
    """Serve recorded API responses at the HTTP layer.

    Usage: ``api({"getMenuById": "menu.json"})`` - a URL containing the key gets that fixture.
    Anything unmatched fails the test, so unexpected requests can't slip through.
    Returns the list of requested URLs.
    """
    from resources.lib.errlib import helpers

    requested = []

    def install(routes):
        def fake_get(url, **kwargs):
            requested.append(url)
            for needle, name in routes.items():
                if needle in url:
                    resp = mock.Mock(status_code=200)
                    resp.json.return_value = load_fixture(name)
                    resp.headers = {}
                    return resp
            raise AssertionError("unexpected request: " + url)

        monkeypatch.setattr(helpers._session, "get", fake_get)
        return requested

    return install
