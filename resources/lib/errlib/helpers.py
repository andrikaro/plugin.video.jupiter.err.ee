# coding: utf-8
import re
import time
from datetime import datetime

import requests

from .constants import USER_AGENT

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
        14: 'red'
    }
    return colours.get(int(color), 'blue')
