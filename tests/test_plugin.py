"""Tests for the plugin entry point (routing and the listing functions)."""
import sys
from unittest import mock

import pytest

from resources.lib.errlib import plugin

xbmcplugin = sys.modules["xbmcplugin"]
xbmcgui = sys.modules["xbmcgui"]
xbmc = sys.modules["xbmc"]


def listed_items():
    """Items passed to the last addDirectoryItems call."""
    return xbmcplugin.addDirectoryItems.call_args[0][1]


# --- router -------------------------------------------------------------

@pytest.mark.parametrize(
    "paramstring,func,args",
    [
        ("", "list_category", ()),
        ("action=category&category=saated", "get_category", ("saated", None)),
        ("action=category&category=saated&block=Eesti", "get_category", ("saated", "Eesti")),
        ("action=section&section=12&sub=false", "get_section", ("12", "false")),
        ("action=listing&category=video", "get_all_shows", ("video", None)),
        ("action=listing&category=video&letter=%C3%9C", "get_all_shows", ("video", "Ü")),
        ("action=search_menu", "search_menu", ()),
        ("action=clear_history", "clear_search_history", ()),
    ],
)
def test_router_dispatch(paramstring, func, args):
    with mock.patch.object(plugin, func) as target:
        plugin.router(paramstring)
    target.assert_called_once_with(*args)


def test_router_search_without_query():
    with mock.patch.object(plugin, "do_search") as do_search:
        plugin.router("action=search")
    do_search.assert_called_once_with(None)


def test_router_search_with_query():
    with mock.patch.object(plugin, "do_search") as do_search:
        plugin.router("action=search&query=kodu")
    do_search.assert_called_once_with("kodu")


def test_router_delete_history():
    with mock.patch.object(plugin, "delete_history_entry") as target:
        plugin.router("action=delete_history&query=kodu")
    target.assert_called_once_with("kodu")


def test_router_unknown_action_raises():
    with pytest.raises(ValueError):
        plugin.router("action=bogus")


def test_router_search_query_with_plus_survives():
    # quote_plus("a+b") == "a%2Bb"; parse_qsl already decodes it.
    with mock.patch.object(plugin, "do_search") as do_search:
        plugin.router("action=search&query=a%2Bb")
    do_search.assert_called_once_with("a+b")


def test_router_delete_history_query_with_plus_survives():
    with mock.patch.object(plugin, "delete_history_entry") as target:
        plugin.router("action=delete_history&query=a%2Bb")
    target.assert_called_once_with("a+b")


# --- search menu / history ---------------------------------------------

def test_search_menu_lists_new_search_and_history():
    history = mock.Mock()
    history.get_history.return_value = [{"query": "kodu", "timestamp": 1}, {"query": "a b", "timestamp": 0}]
    with mock.patch.object(plugin, "SearchHistory", return_value=history):
        plugin.search_menu()
    urls = [i[0] for i in listed_items()]
    assert urls[0].endswith("?action=search")
    assert urls[1].endswith("?action=search&query=kodu")
    assert urls[2].endswith("?action=search&query=a+b")
    assert urls[-1].endswith("?action=clear_history")
    xbmcplugin.endOfDirectory.assert_called_once()


def test_search_menu_without_history_has_no_clear_item():
    history = mock.Mock()
    history.get_history.return_value = []
    with mock.patch.object(plugin, "SearchHistory", return_value=history):
        plugin.search_menu()
    urls = [i[0] for i in listed_items()]
    assert len(urls) == 1 and urls[0].endswith("?action=search")


def test_clear_history_confirmed():
    xbmcgui.Dialog.return_value.yesno.return_value = True
    history = mock.Mock()
    with mock.patch.object(plugin, "SearchHistory", return_value=history):
        plugin.clear_search_history()
    history.clear.assert_called_once()
    xbmc.executebuiltin.assert_called_with("Container.Refresh")


def test_clear_history_declined():
    xbmcgui.Dialog.return_value.yesno.return_value = False
    history = mock.Mock()
    with mock.patch.object(plugin, "SearchHistory", return_value=history):
        plugin.clear_search_history()
    history.clear.assert_not_called()
    xbmc.executebuiltin.assert_called_with("Container.Refresh")


def test_delete_history_entry():
    history = mock.Mock()
    with mock.patch.object(plugin, "SearchHistory", return_value=history):
        plugin.delete_history_entry("kodu")
    history.remove_entry.assert_called_once_with("kodu")
    xbmc.executebuiltin.assert_called_with("Container.Refresh")


# --- do_search ----------------------------------------------------------

def fake_search(response=(1, 0), results=None):
    s = mock.Mock()
    s.get_response.return_value = response
    results = results if results is not None else {"video": [{"id": 5, "heading": "Hit"}], "audio": []}
    s.get_results.side_effect = lambda content_type: results[content_type]
    return s


def test_do_search_records_history_and_lists_results():
    history = mock.Mock()
    with mock.patch.object(plugin, "SearchHistory", return_value=history), \
            mock.patch.object(plugin, "Search", return_value=fake_search()) as Search:
        plugin.do_search("kodu")
    Search.assert_called_once_with(search_phrase="kodu")
    history.add_entry.assert_called_once_with("kodu")
    urls = [i[0] for i in listed_items()]
    assert any(u.endswith("?action=section&section=5&sub=false") for u in urls)
    xbmcplugin.endOfDirectory.assert_called_once()


def test_do_search_prompts_when_no_query():
    with mock.patch.object(plugin, "get_search_string", return_value="") as prompt, \
            mock.patch.object(plugin, "Search") as Search:
        plugin.do_search()
    prompt.assert_called_once()
    Search.assert_not_called()


def test_do_search_cancel_ends_directory_unsuccessfully():
    with mock.patch.object(plugin, "get_search_string", return_value=None):
        plugin.do_search()
    xbmcplugin.endOfDirectory.assert_called_once_with(plugin._handle, succeeded=False)


def test_do_search_survives_api_failure():
    broken = mock.Mock()
    broken.get_response.return_value = None
    broken.get_results.return_value = None
    with mock.patch.object(plugin, "SearchHistory"), mock.patch.object(plugin, "Search", return_value=broken):
        plugin.do_search("kodu")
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
    with mock.patch.object(plugin, "Menu", return_value=menu):
        plugin.list_category()
    urls = [i[0] for i in listed_items()]
    assert urls[0].endswith("?action=search_menu")
    assert urls[1].endswith("?action=category&category=telesaated")
    assert urls[2].endswith("?action=category&category=uudised")
    assert urls[3].endswith("?action=listing&category=telesaated")
    assert len(urls) == 4
    xbmcplugin.endOfDirectory.assert_called_once()


def fake_category(blocks):
    """Category stand-in: blocks maps header -> list of [id, heading, image, plot]."""
    cat = mock.Mock()
    cat.get_categories.return_value = list(blocks)
    cat.get_gategory_items.side_effect = lambda header: blocks[header]
    cat.count_items.side_effect = lambda header: len(blocks[header])
    return cat


def test_get_category_lists_blocks_as_folders_first():
    cat = fake_category({
        "Eesti": [[7, "Show", "https://img", "Plot"], [8, "Other", "", ""]],
        "Draama": [[9, "Drama", "", ""]],
    })
    with mock.patch.object(plugin, "Category", return_value=cat):
        plugin.get_category("filmid")
    items = listed_items()
    assert [i[0].split("?", 1)[1] for i in items] == [
        "action=category&block=Eesti&category=filmid",
        "action=category&block=Draama&category=filmid",
    ]
    assert all(i[2] is True for i in items)
    assert items[0][1].label.endswith("(2)") and items[1][1].label.endswith("(1)")
    cat.get_gategory_items.assert_not_called()  # nothing is expanded until a block is opened
    xbmcplugin.endOfDirectory.assert_called_once()


def test_get_category_block_lists_only_that_blocks_shows():
    cat = fake_category({
        "Eesti": [[7, "Show", "https://img", "Plot"]],
        "Draama": [[9, "Drama", "", ""]],
    })
    with mock.patch.object(plugin, "Category", return_value=cat):
        plugin.get_category("filmid", "Draama")
    items = listed_items()
    assert len(items) == 1
    assert items[0][0].endswith("?action=section&section=9&sub=false")


def test_get_category_with_a_single_block_skips_the_block_level():
    cat = fake_category({"Kõik": [[7, "Show", "https://img", "Plot"]]})
    with mock.patch.object(plugin, "Category", return_value=cat):
        plugin.get_category("sport")
    items = listed_items()
    assert len(items) == 1
    assert items[0][0].endswith("?action=section&section=7&sub=false")


def test_block_names_with_special_characters_roundtrip_through_the_router():
    url = plugin.build_url("category", category="raadioteater", block='Kuuldemängusari "Isapuhkus" & co')
    with mock.patch.object(plugin, "get_category") as target:
        plugin.router(url.split("?", 1)[1])
    target.assert_called_once_with("raadioteater", 'Kuuldemängusari "Isapuhkus" & co')


def test_get_all_shows_without_letter_lists_the_index(api):
    api({"getSeriesData": "series_list_video.json"})
    plugin.get_all_shows("video")
    items = listed_items()
    labels = [i[1].label for i in items]
    assert all(i[2] is True for i in items)
    assert all("action=listing&category=video&letter=" in i[0] for i in items)
    assert all(label.endswith(")") for label in labels)  # "<letter> (<count>)"
    xbmcplugin.endOfDirectory.assert_called_once()


def test_get_all_shows_with_letter_lists_those_shows(api):
    api({"getSeriesData": "series_list_video.json"})
    from resources.lib.errlib.shows import bucket_for, load_shows

    first = load_shows("video")[0]
    xbmcplugin.reset_mock()
    plugin.get_all_shows("video", bucket_for(first["heading"]))
    items = listed_items()
    assert items[0][1].label == first["heading"]
    assert items[0][0].endswith("?action=section&section={}&sub=false".format(first["id"]))


def test_listing_type_comes_from_menu_link_not_display_name():
    from resources.lib.errlib.menu import listing_type

    assert listing_type({"name": "Whatever it is called now", "link": "/video"}) == "video"
    assert listing_type({"name": "Audio", "link": "//eestiraadio.err.ee"}) is None
    assert listing_type({"name": "x", "link": ""}) is None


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
    with mock.patch.object(plugin, "Content", return_value=data):
        plugin.get_section("5", "false")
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
    with mock.patch.object(plugin, "Content", return_value=data):
        plugin.get_section("5", "false")
    items = listed_items()
    assert len(items) == 1
    assert items[0][0] == "http://cdn/a.m3u8"
    xbmcplugin.endOfDirectory.assert_called_once()


def test_get_section_unknown_page_type_lists_nothing():
    data = mock.Mock()
    data.get_page_type.return_value = None
    data.get_seasonlist_type.return_value = None
    with mock.patch.object(plugin, "Content", return_value=data):
        plugin.get_section("5", "false")
    xbmcplugin.endOfDirectory.assert_called_once()


# --- build_url ----------------------------------------------------------

def test_build_url_puts_action_first_and_sorts_rest():
    assert plugin.build_url("section", sub="false", section=5).endswith(
        "?action=section&section=5&sub=false"
    )


def test_build_url_encodes_values():
    url = plugin.build_url("search", query="a+b&c=d õ")
    assert url.endswith("?action=search&query=a%2Bb%26c%3Dd+%C3%B5")


def test_build_url_roundtrips_through_router():
    url = plugin.build_url("search", query="a+b&c=d õ 100%")
    with mock.patch.object(plugin, "do_search") as do_search:
        plugin.router(url.split("?", 1)[1])
    do_search.assert_called_once_with("a+b&c=d õ 100%")
