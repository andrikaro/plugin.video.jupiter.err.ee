# coding: utf-8
"""Addon profile directory and crash-safe file helpers."""
from __future__ import absolute_import, unicode_literals

import io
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


def replace(src, dst):
    """Atomically move src over dst (os.replace is Python 3 only)."""
    if hasattr(os, "replace"):
        os.replace(src, dst)
    else:
        if os.path.exists(dst):
            os.remove(dst)  # Python 2 on Windows can't rename over an existing file
        os.rename(src, dst)


def write_json(path, obj, **dump_kwargs):
    """Write JSON via a temp file so a crash can't leave a truncated file."""
    directory = os.path.dirname(path)
    if not os.path.exists(directory):
        os.makedirs(directory)
    tmp = path + ".tmp"
    with io.open(tmp, "wb") as f:
        f.write(json.dumps(obj, **dump_kwargs).encode("utf-8"))
    replace(tmp, path)
