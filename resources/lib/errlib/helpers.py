import re
import time
from datetime import datetime

import requests

from . import cache
from .constants import USER_AGENT
from .log import log

_session = requests.Session()


def download_url(url, header=None, retries=3, timeout=10):
    """GET a URL, retrying transient network errors with a short backoff."""
    headers = dict(header) if header else {}
    headers["User-Agent"] = USER_AGENT
    last_error = None
    for attempt in range(retries):
        try:
            response = _session.get(url, headers=headers, timeout=timeout)
            response.raise_for_status()
            return response
        except requests.RequestException as error:
            last_error = error
            if attempt < retries - 1:
                time.sleep(0.5 * (attempt + 1))
    raise RuntimeError("Could not open URL: {}".format(url), last_error)


DEFAULT_TTL = 60  # seconds, when the server gives no Cache-Control max-age


def _max_age(response):
    header = getattr(response, "headers", {}).get("Cache-Control")
    match = re.search(r"max-age=(\d+)", header) if isinstance(header, str) else None
    return int(match.group(1)) if match else DEFAULT_TTL


def get_json(url, ttl=None, timeout=10, should_cache=None):
    """Fetch JSON, using the local cache.

    ttl: seconds to keep the result; default is the server's Cache-Control max-age.
    should_cache: optional predicate on the parsed data; return False to skip storing.
    If the request fails and an expired copy exists, that copy is returned instead.
    """
    cached = cache.get(url)
    if cached is not None:
        return cached
    try:
        response = download_url(url, timeout=timeout)
        data = response.json()
    except (RuntimeError, ValueError):
        stale = cache.get(url, allow_stale=True)
        if stale is None:
            raise
        log("Using stale cache for {}".format(url))
        return stale
    if should_cache is None or should_cache(data):
        seconds = _max_age(response) if ttl is None else ttl
        if seconds > 0:
            cache.set(url, data, seconds)
    return data


def strip_tags(string):
    # simple, unsafe stripper
    if not string:
        return ""
    return re.sub('<[^<]+?>', '', string)


def convert_timestamp(input):
    if input is None:
        return ""
    return datetime.fromtimestamp(int(input)).strftime('%Y-%m-%d %H:%M:%S')


def get_subtitle_language(lang):
    # helper function to map human readable settings to required abbreviation
    if int(lang) == 0:
        return "ET"
    elif int(lang) == 1:
        return "VA"
    elif int(lang) == 2:
        return "RU"
    else:
        pass


def get_colour(color):
    """Kodi colour name for a colour setting value, or None to use the skin's own text colour."""
    colours = {
        0: 'white',
        1: 'ivory',
        2: 'silver',
        3: 'gray',
        4: 'limegreen',
        5: 'green',
        6: 'lightblue',
        7: 'blue',
        8: 'deeppink',
        9: 'turquoise',
        10: 'gold',
        11: 'yellow',
        12: 'brown',
        13: 'orange',
        14: 'red',
        15: None,  # skin default: leave the text uncoloured
    }
    return colours.get(int(color))
