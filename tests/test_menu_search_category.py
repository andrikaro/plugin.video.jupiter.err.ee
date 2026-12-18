# coding: utf-8
import json
from unittest import mock
from urllib.parse import unquote

import pytest

from resources.lib.errlib import helpers
from resources.lib.errlib import menu as menu_module
from resources.lib.errlib import search as search_module
from resources.lib.errlib.category import Category
from resources.lib.errlib.menu import Menu
from resources.lib.errlib.search import Search

# --- Menu ---------------------------------------------------------------

def test_menu_url_and_items(fake_response):
    payload = {"data": {"items": [{"name": "Telesaated"}]}}
    with mock.patch.object(menu_module, "get_json", return_value=payload) as dl:
        menu = Menu()
    assert dl.call_args[0][0] == "https://services.err.ee/api/v2/menu/getMenuById?menuId=555"
    assert menu.get_menu_items() == [{"name": "Telesaated"}]


# --- Search -------------------------------------------------------------

SEARCH_PAYLOAD = {
    "video": {"totalFound": 2, "contents": [{"id": 1, "heading": "A"}]},
    "audio": {"totalFound": 0, "contents": []},
}


def make_search(fake_response, phrase="kodu", payload=SEARCH_PAYLOAD):
    with mock.patch.object(search_module, "get_json", return_value=payload) as dl:
        s = Search(search_phrase=phrase)
    return s, dl


def test_search_results(fake_response):
    s, _ = make_search(fake_response)
    assert s.get_response() == (2, 0)
    assert s.get_results("video") == [{"id": 1, "heading": "A"}]
    assert s.get_results("audio") == []


def test_search_url_contains_phrase(fake_response):
    _, dl = make_search(fake_response, "kodu")
    url = dl.call_args[0][0]
    assert url.startswith("https://services.err.ee/api/search/getVodContents/?type=&options=")
    assert '"phrase":"kodu"' in unquote(url)


def test_search_phrase_with_special_chars_is_url_encoded(fake_response):
    _, dl = make_search(fake_response, "a&b=c#d")
    url = dl.call_args[0][0]
    assert "&b=c" not in url and "#" not in url


def test_search_bad_payload_returns_none(fake_response):
    s, _ = make_search(fake_response, payload={})
    assert s.get_response() is None
    assert s.get_results("video") is None


def test_search_phrase_with_quote_keeps_options_valid_json(fake_response):
    _, dl = make_search(fake_response, 'say "hi"')
    url = dl.call_args[0][0]
    options = unquote(url.split("options=", 1)[1])
    assert json.loads(options)["phrase"] == 'say "hi"'


# --- Category -----------------------------------------------------------

CATEGORY_PAYLOAD = {
    "data": {
        "category": {
            "frontPage": [
                {
                    "header": "Uued saated",
                    "data": [
                        {
                            "id": 1,
                            "heading": "One",
                            "photos": [{"photoTypes": {"17": {"url": "https://img/17.jpg"}}}],
                            "lead": "<b>Lead</b>",
                        },
                        {
                            "id": 2,
                            "heading": "Two",
                            "verticalPhotos": [{"photoUrlOriginal": "https://img/v.jpg"}],
                        },
                        {"id": 3, "heading": "Three"},
                    ],
                },
                {"header": "Jätka vaatamist", "data": []},
            ]
        }
    }
}


@pytest.fixture
def category(fake_response):
    with mock.patch.object(helpers, "get_json", return_value=CATEGORY_PAYLOAD) as dl:
        cat = Category("saated")
    cat._dl = dl
    return cat


def test_category_url(category):
    assert category._dl.call_args[0][0] == (
        "https://services.err.ee/api/v2/category/getByUrl?url=saated&domain=jupiter.err.ee"
    )


def test_category_telekava_maps_to_etv(fake_response):
    with mock.patch.object(helpers, "get_json", return_value=CATEGORY_PAYLOAD) as dl:
        Category("telekava")
    assert "getByUrl?url=etv&domain=" in dl.call_args[0][0]


def test_categories_skip_continue_watching(category):
    assert category.get_categories() == ["Uued saated"]


def test_category_items_photo_fallbacks_and_lead(category):
    items = category.get_gategory_items("Uued saated")
    assert items == [
        [1, "One", "https://img/17.jpg", "Lead"],
        [2, "Two", "https://img/v.jpg", ""],
        [3, "Three", "", ""],
    ]


def test_category_items_unknown_category_is_empty(category):
    assert category.get_gategory_items("nope") == []


def test_session_block_hidden_by_key_even_if_header_is_renamed(fake_response):
    payload = {"data": {"category": {"frontPage": [
        {"header": "Continue (renamed)", "userBasedTimeline": True, "data": []},
        {"header": "Uued saated", "data": []},
    ]}}}
    with mock.patch.object(helpers, "get_json", return_value=payload):
        assert Category("x").get_categories() == ["Uued saated"]
