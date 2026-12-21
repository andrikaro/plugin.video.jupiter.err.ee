"""Opt-in checks against the real ERR API: ``RUN_LIVE=1 uv run pytest tests/test_live_contract.py``.

Verifies that the fields the addon relies on still exist. Skipped by default (network, slow:
the full video series list is ~2 MB and can take 15 s uncached).
"""
import os

import pytest

from resources.lib.errlib.category import Category
from resources.lib.errlib.content import Content
from resources.lib.errlib.menu import Menu
from resources.lib.errlib.search import Search

pytestmark = pytest.mark.skipif(not os.environ.get("RUN_LIVE"), reason="set RUN_LIVE=1 to hit the real API")


def _status_code(error):
    """HTTP status behind download_url's RuntimeError, or None."""
    cause = error.args[1] if len(error.args) > 1 else None
    return getattr(getattr(cause, "response", None), "status_code", None)


def test_menu_and_category_and_content():
    video = Menu().get_menu_items()[0]
    sub = video["kids"][1]
    cat = Category(sub["link"].replace("/", ""))
    headers = cat.get_categories()
    assert headers
    item_id = next(i[0] for h in headers for i in cat.get_gategory_items(h))
    page = Content(item_id)
    assert page.get_page_type() in ("series", "movie", "episode", "show")


def test_search():
    totals = Search(search_phrase="kodu").get_response()
    assert totals and totals[0] > 0


def test_live_channels_still_match_the_api():
    from resources.lib.errlib import live
    from resources.lib.errlib.helpers import get_json

    for channel in live.CHANNELS:
        url = "https://services.err.ee/api/v2/category/getByUrl?url={}&domain=jupiter.err.ee".format(channel.id)
        blocks = get_json(url)["data"]["category"]["frontPage"]
        media = next(b["liveMedia"] for b in blocks if b.get("liveBlock"))
        assert media["src"].endswith("/live/{}.m3u8".format(channel.id))
        assert media["config"]["type"] == channel.kind


def test_tv_channels_publish_dash_and_a_widevine_licence():
    from resources.lib.errlib import live

    for channel in (c for c in live.CHANNELS if c.kind == live.TV):
        stream = live.resolve(channel)
        assert stream.drm and stream.url.endswith(".mpd") and stream.license_server and stream.token


def test_tv_manifests_are_reachable():
    from resources.lib.errlib import live
    from resources.lib.errlib.helpers import download_url

    for channel in (c for c in live.CHANNELS if c.kind == live.TV):
        try:
            manifest = download_url(live.resolve(channel).url).text
        except RuntimeError as error:
            # live.err.ee answers GitHub's runners with 403, while the same URL works from Estonia.
            # Only excuse that there: a 403 anywhere else, or any other error, is still a failure.
            if os.environ.get("GITHUB_ACTIONS") and _status_code(error) == 403:
                pytest.skip("live.err.ee refuses GitHub Actions runners (403): run this test locally")
            raise
        assert "<MPD" in manifest
