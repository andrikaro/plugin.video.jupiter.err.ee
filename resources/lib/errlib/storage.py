"""Addon profile directory and crash-safe file helpers."""

import json
import os

try:
    import xbmcaddon
    import xbmcvfs
except ImportError:  # outside Kodi
    xbmcaddon = None
    xbmcvfs = None


def profile_dir():
    """Directory for addon-owned data (search history, cache)."""
    if xbmcaddon is not None:
        return xbmcvfs.translatePath(xbmcaddon.Addon().getAddonInfo("profile"))
    return os.path.expanduser("~/.kodi/userdata/addon_data/plugin.video.jupiter.err.ee/")


def write_json(path, obj, **dump_kwargs):
    """Write JSON via a temp file so a crash can't leave a truncated file."""
    directory = os.path.dirname(path)
    if not os.path.exists(directory):
        os.makedirs(directory)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, **dump_kwargs)
    os.replace(tmp, path)
