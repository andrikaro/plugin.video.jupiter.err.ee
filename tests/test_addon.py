# coding: utf-8
"""Tests for the plugin entry point (routing and the listing functions)."""
import sys
from unittest import mock

import pytest

import addon

xbmcplugin = sys.modules["xbmcplugin"]


def listed_items():
    """Items passed to the last addDirectoryItems call."""
    return xbmcplugin.addDirectoryItems.call_args[0][1]


# --- router -------------------------------------------------------------

@pytest.mark.parametrize(
    "paramstring,func,args",
    [
        ("", "list_category", ()),
        ("action=category&category=saated", "get_category", ("saated",)),
        ("action=section&section=12&sub=false", "get_section", ("12", "false")),
        ("action=listing&category=saated", "get_all_shows", ("saated",)),
        ("action=search", "do_search", (None,)),
    ],
)
def test_router_dispatch(paramstring, func, args):
    with mock.patch.object(addon, func) as target:
        addon.router(paramstring)
    target.assert_called_once_with(*args)


def test_router_unknown_action_raises():
    with pytest.raises(ValueError):
        addon.router("action=bogus")


# --- search -------------------------------------------------------------

def fake_search(response=(1, 0), results=None):
    s = mock.Mock()
    s.get_response.return_value = response
    results = results if results is not None else {"video": [{"id": 5, "heading": "Hit"}], "audio": []}
    s.get_results.side_effect = lambda content_type: results[content_type]
    return s


def test_do_search_lists_results():
    with mock.patch.object(addon, "get_search_string", return_value="kodu"), \
            mock.patch.object(addon, "Search", return_value=fake_search()) as Search:
        addon.do_search()
    Search.assert_called_once_with(search_phrase="kodu")
    urls = [i[0] for i in listed_items()]
    assert any(u.endswith("?action=section&section=5&sub=false") for u in urls)
    xbmcplugin.endOfDirectory.assert_called_once()


@pytest.mark.xfail(strict=True, raises=TypeError, reason="API failure crashes do_search (to fix)")
def test_do_search_survives_api_failure():
    broken = mock.Mock()
    broken.get_response.return_value = None
    broken.get_results.return_value = None
    with mock.patch.object(addon, "get_search_string", return_value="kodu"), \
            mock.patch.object(addon, "Search", return_value=broken):
        addon.do_search()
    xbmcplugin.endOfDirectory.assert_called_once()


# --- main listing / category / shows -----------------------------------

def test_list_category_builds_menu():
    menu = mock.Mock()
    menu.get_menu_items.return_value = [
        {
            "name": "Telesaated",
            "link": "/telesaated",
            "kids_count": 2,
            "kids": [
                {"name": "Uudised", "link": "/uudised", "kids_count": 0},
                {"name": "Audio nested", "link": "/audio", "kids_count": 5},  # skipped (>=2 kids)
            ],
        },
        {"name": "Empty", "link": "/empty", "kids_count": 0, "kids": []},  # skipped
    ]
    with mock.patch.object(addon, "Menu", return_value=menu):
        addon.list_category()
    urls = [i[0] for i in listed_items()]
    assert urls[0].endswith("?action=search_menu")
    assert urls[1].endswith("?action=category&category=telesaated")
    assert urls[2].endswith("?action=category&category=uudised")
    assert urls[3].endswith("?action=listing&category=telesaated")
    assert len(urls) == 4
    xbmcplugin.endOfDirectory.assert_called_once()


def test_get_category_lists_sections():
    cat = mock.Mock()
    cat.get_categories.return_value = ["Uued"]
    cat.get_gategory_items.return_value = [[7, "Show", "https://img", "Plot"]]
    with mock.patch.object(addon, "Category", return_value=cat):
        addon.get_category("saated")
    items = listed_items()
    assert len(items) == 2  # header + one show
    assert items[1][0].endswith("?action=section&section=7&sub=false")
    xbmcplugin.endOfDirectory.assert_called_once()


def test_get_all_shows():
    resp = mock.Mock()
    resp.json.return_value = {
        "data": {
            "items": [
                {"id": 1, "heading": "A", "photos": [{"photoUrlOriginal": "x"}]},
                {"id": 2, "heading": "B", "photos": [{}]},
            ]
        }
    }
    with mock.patch.object(addon.helpers, "download_url", return_value=resp) as dl:
        addon.get_all_shows("telesaated")
    assert dl.call_args[0][0].endswith("/series/getSeriesData?type=telesaated")
    urls = [i[0] for i in listed_items()]
    assert urls[0].endswith("?action=section&section=1&sub=false")
    assert urls[1].endswith("?action=section&section=2&sub=false")


# --- get_section --------------------------------------------------------

def test_get_section_series_lists_seasons_and_episodes():
    data = mock.Mock()
    data.get_page_type.return_value = "series"
    data.get_seasonlist_type.return_value = "seasonal"
    season = {"id": 1, "firstContentId": 100, "contents": [{"id": 11, "heading": "Ep", "subHeading": ""}]}
    data.get_season.return_value = [season]
    data.get_item_id.return_value = 1
    data.get_primaryid.return_value = 100
    data.get_item_contents.return_value = season["contents"]
    data.get_item_subheading.return_value = ""
    data.get_item_heading.return_value = "Ep"
    data.get_item_photo.return_value = "img"
    with mock.patch.object(addon, "Content", return_value=data):
        addon.get_section("5", "false")
    urls = [i[0] for i in listed_items()]
    assert urls[0].endswith("?action=section&section=100&sub=marine")
    assert urls[1].endswith("?action=section&section=11&sub=false")


def test_get_section_movie_adds_playable_item():
    data = mock.Mock()
    data.get_page_type.return_value = "movie"
    data.get_seasonlist_type.return_value = None
    data.get_heading.return_value = "Film"
    data.get_hls.return_value = "http://cdn/a.m3u8"
    data.get_body.return_value = "<p>plot</p>"
    data.get_drm.return_value = False
    data.get_subtitles.return_value = None
    data.get_photo.return_value = "img"
    with mock.patch.object(addon, "Content", return_value=data):
        addon.get_section("5", "false")
    items = listed_items()
    assert len(items) == 1
    assert items[0][0] == "http://cdn/a.m3u8"
    xbmcplugin.endOfDirectory.assert_called_once()


@pytest.mark.xfail(strict=True, raises=TypeError, reason="`None in 'series'` raises (to fix)")
def test_get_section_unknown_page_type_lists_nothing():
    data = mock.Mock()
    data.get_page_type.return_value = None
    data.get_seasonlist_type.return_value = None
    with mock.patch.object(addon, "Content", return_value=data):
        addon.get_section("5", "false")
    xbmcplugin.endOfDirectory.assert_called_once()
