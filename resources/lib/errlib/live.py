"""ERR's live TV and radio channels.

The website's "Otse" page is not a listing of shows: each channel's category page carries a
``liveBlock`` whose ``liveMedia.src`` is a plain, public HLS stream (``//live.err.ee/live/<id>.m3u8``).
The set of channels hardly ever changes, so it is listed here instead of being discovered with one
API request per channel; ``tests/test_live_contract.py`` checks it against the real API.
"""

import random
from collections import namedtuple
from urllib.parse import urlsplit, urlunsplit

from .constants import ERR_API_BASEURL, ERR_API_VERSION
from .helpers import get_json
from .log import debug, log

LIVE_URL = "https://live.err.ee/live/{}.m3u8"

Channel = namedtuple("Channel", "id name kind image")

TV = "video"
RADIO = "audio"

CHANNELS = [
    Channel("etv", "ETV", TV, "https://s.err.ee/www/images/live/etv.jpg"),
    Channel("etv2", "ETV2", TV, "https://s.err.ee/www/images/live/etv2.jpg"),
    Channel("etvpluss", "ETV+", TV, "https://s.err.ee/photo/crop/2019/01/31/593722h0533t37.jpg"),
    Channel("vikerraadio", "Vikerraadio", RADIO, "https://s.err.ee/photo/crop/2023/11/23/2160406he947t37.jpg"),
    Channel("klassikaraadio", "Klassikaraadio", RADIO, "https://s.err.ee/photo/crop/2019/09/25/689820hd857t37.png"),
    Channel("raadio2", "Raadio 2", RADIO, "https://s.err.ee/photo/crop/2017/10/25/439209h6be6t37.png"),
    Channel("raadio4", "Raadio 4", RADIO, "https://s.err.ee/photo/crop/2017/09/07/402900h1642t37.jpg"),
    Channel("raadiotallinn", "Raadio Tallinn", RADIO, "https://s.err.ee/photo/crop/2018/05/25/509097h1a7ft37.webp"),
]


def stream_url(channel):
    return LIVE_URL.format(channel.id)


def with_session_id(url):
    """Insert the random session number ERR's own player puts in front of the path.

    ``https://live.err.ee/etv/etv.isml/manifest.mpd`` answers ``400 Bad Request``; the same URL as
    ``https://live.err.ee/<14 random digits>/etv/etv.isml/manifest.mpd`` works (any number does).
    """
    parts = urlsplit(url)
    path = "/{}{}".format(random.randrange(10**13, 10**14), parts.path)
    return urlunsplit(parts._replace(path=path))


Stream = namedtuple("Stream", "url drm license_server token")


def plain_stream(channel):
    return Stream(stream_url(channel), False, None, None)


def resolve(channel):
    """How to play a channel right now.

    The plain HLS URL only works for clear streams: the TV segments answer ``403`` with a
    ``drm: true`` header, so TV is played through the DASH + Widevine details published in the
    channel's ``liveMedia.config.drm`` (the JWT is a licence token: never cached, never logged).
    Radio publishes no DRM sources and plays the plain HLS stream.
    """
    url = "{}{}/category/getByUrl?url={}&domain=jupiter.err.ee".format(
        ERR_API_BASEURL, ERR_API_VERSION, channel.id
    )
    try:
        blocks = get_json(url, should_cache=lambda data: False)["data"]["category"]["frontPage"]
        media = next(block["liveMedia"] for block in blocks if block.get("liveBlock"))
        drm = media["config"].get("drm") or {}
    except (RuntimeError, ValueError, KeyError, StopIteration, TypeError) as error:
        log("live {}: could not read the channel page ({!r}); trying the plain stream".format(channel.id, error))
        return plain_stream(channel)
    sources = drm.get("srcs") or {}
    server = (drm.get("licenseServerUrls") or {}).get("widevine")
    if sources.get("dash") and drm.get("jwt") and server:
        return Stream(with_session_id(sources["dash"]), True, server, drm["jwt"])
    debug("live {}: no DRM sources published, using the plain stream".format(channel.id))
    return plain_stream(channel)
