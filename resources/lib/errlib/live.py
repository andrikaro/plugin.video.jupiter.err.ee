"""ERR's live TV and radio channels.

The website's "Otse" page is not a listing of shows: each channel's category page carries a
``liveBlock`` whose ``liveMedia.src`` is a plain, public HLS stream (``//live.err.ee/live/<id>.m3u8``).
The set of channels hardly ever changes, so it is listed here instead of being discovered with one
API request per channel; ``tests/test_live_contract.py`` checks it against the real API.
"""

from collections import namedtuple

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
