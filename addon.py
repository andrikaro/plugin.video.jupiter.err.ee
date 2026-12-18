# coding: utf-8
"""Kodi entry point; the plugin itself lives in resources/lib/errlib/plugin.py."""
import sys

from resources.lib.errlib import plugin

if __name__ == "__main__":
    # sys.argv[2] is the query string including the leading '?'
    plugin.router(sys.argv[2][1:])
