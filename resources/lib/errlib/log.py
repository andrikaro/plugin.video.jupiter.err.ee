"""Logging that works both inside Kodi (xbmc.log) and in plain Python (tests)."""
try:
    import xbmc
except ImportError:  # outside Kodi
    xbmc = None


def log(message, level=None):
    """Log a problem (warning level unless told otherwise)."""
    text = "[jupiter.err.ee] {}".format(message)
    if xbmc is not None:
        xbmc.log(text, xbmc.LOGWARNING if level is None else level)
    else:
        print(text)


def debug(message):
    """Routine tracing: only in Kodi's log when debug logging is switched on."""
    log(message, xbmc.LOGDEBUG if xbmc is not None else None)
