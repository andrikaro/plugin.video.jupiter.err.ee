# coding: utf-8
"""Logging that works both inside Kodi (xbmc.log) and in plain Python (tests)."""
try:
    import xbmc
except ImportError:  # outside Kodi
    xbmc = None


def log(message, level=None):
    text = "[jupiter.err.ee] {}".format(message)
    if xbmc is not None:
        xbmc.log(text, xbmc.LOGWARNING if level is None else level)
    else:
        print(text)
