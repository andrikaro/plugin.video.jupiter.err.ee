# coding: utf-8
"""Test setup: stub out the Kodi Python modules so the addon imports outside Kodi."""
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


@pytest.fixture
def fake_response():
    """Build an object that looks like requests.Response for .json()."""

    def make(payload):
        resp = mock.Mock()
        resp.json.return_value = payload
        return resp

    return make
