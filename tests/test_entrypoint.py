# coding: utf-8
"""addon.py is what Kodi runs; it must stay a thin shim (kodi-addon-checker limits it to 15 lines)."""
import os
import runpy
import sys
from unittest import mock

ADDON_PY = os.path.join(os.path.dirname(__file__), "..", "addon.py")


def test_addon_py_is_a_thin_entry_point():
    with open(ADDON_PY) as f:
        code_lines = [line for line in f if line.strip() and not line.strip().startswith("#")]
    assert len(code_lines) <= 15


def test_addon_py_routes_the_query_string():
    with mock.patch("resources.lib.errlib.plugin.router") as router, \
            mock.patch.object(sys, "argv", ["plugin://x/", "1", "?action=search_menu"]):
        runpy.run_path(ADDON_PY, run_name="__main__")
    router.assert_called_once_with("action=search_menu")
