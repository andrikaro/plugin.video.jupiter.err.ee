# coding: utf-8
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
