"""Tests for the plugin entry point (routing and the listing functions)."""
import re
import sys
from unittest import mock
from urllib.parse import parse_qsl

import pytest

from resources.lib.errlib import plugin

xbmcplugin = sys.modules["xbmcplugin"]
xbmcgui = sys.modules["xbmcgui"]
xbmc = sys.modules["xbmc"]
xbmcaddon = sys.modules["xbmcaddon"]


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
                {"name": "Otse", "link": "/telekava", "kids_count": 0},  # replaced by the live list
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
    assert urls[1].endswith("?action=live")
    assert urls[2].endswith("?action=category&category=telesaated")
    assert urls[3].endswith("?action=category&category=uudised")
    assert urls[4].endswith("?action=listing&category=telesaated")
    assert len(urls) == 5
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

def episode(i, heading="Ep"):
    return {"id": i, "heading": heading, "subHeading": "", "episode": 1}


def season(season_id, first_content_id, episodes=None):
    entry = {"id": season_id, "firstContentId": first_content_id}
    if episodes is not None:
        entry["contents"] = episodes
    return entry


def series_page(seasons, season_type="seasonal"):
    return {"data": {"pageType": "series", "seasonList": {"type": season_type, "items": seasons}}}


def movie_page(hls="http://cdn/a.m3u8", page_type="movie", heading="Film"):
    media = {"type": "video", "src": {"hls": "//cdn/a.m3u8"}, "restrictions": {"drm": False}}
    if hls is None:
        media["src"] = {}
    return {"data": {"pageType": page_type, "mainContent": {"heading": heading, "body": "<p>plot</p>", "medias": [media]}}}


@pytest.fixture
def pages(monkeypatch):
    """Serve fake content pages by id: pages({"5": payload}); returns the ids that were requested."""
    from resources.lib.errlib import content as content_module

    served, requested = {}, []

    def fake_get_json(url, **kwargs):
        content_id = url.rsplit("contentId=", 1)[1]
        requested.append(content_id)
        return served[content_id]

    monkeypatch.setattr(content_module, "get_json", fake_get_json)

    def serve(mapping):
        served.update({str(k): v for k, v in mapping.items()})
        return requested

    return serve


def urls():
    return [i[0].split("?", 1)[1] for i in listed_items()]


def played():
    return xbmc.Player.return_value.play


def test_multiple_seasons_list_season_folders_and_episodes(pages):
    pages({"5": series_page([season(1, 100, [episode(11), episode(12)]), season(2, 200)])})
    plugin.get_section("5", "false")
    assert urls() == [
        "action=section&section=100&sub=marine",   # Hooaeg: 1
        "action=play&section=11",
        "action=play&section=12",
        "action=section&section=200&sub=marine",   # Hooaeg: 2
    ]
    played().assert_not_called()


def test_single_season_has_no_season_folder(pages):
    pages({"5": series_page([season(1, 100, [episode(11), episode(12)])], "shortSeriesList")})
    plugin.get_section("5", "false")
    assert urls() == ["action=play&section=11", "action=play&section=12"]
    played().assert_not_called()


def test_series_with_one_episode_plays_it(pages):
    requested = pages({"5": series_page([season(1, 100, [episode(11)])], "shortSeriesList"), "11": movie_page(page_type="episode")})
    plugin.get_section("5", "false")
    assert requested == ["5", "11"]
    played().assert_called_once()
    assert played().call_args[0][0] == "http://cdn/a.m3u8"
    xbmcplugin.addDirectoryItems.assert_not_called()
    xbmcplugin.endOfDirectory.assert_called_once_with(plugin._handle, succeeded=False)


def test_descending_into_a_single_episode_happens_once(pages):
    # a broken page whose only "episode" is the series itself must not recurse forever
    page = series_page([season(1, 100, [episode(5)])], "shortSeriesList")
    requested = pages({"5": page})
    plugin.get_section("5", "false")
    assert requested == ["5", "5"]
    assert urls() == ["action=play&section=5"]
    played().assert_not_called()


@pytest.mark.parametrize("page_type", ["movie", "episode"])
def test_movie_or_episode_page_plays_instead_of_listing_one_item(pages, page_type):
    pages({"7": movie_page(page_type=page_type)})
    plugin.get_section("7", "false")
    played().assert_called_once()
    video, item = played().call_args[0]
    assert video == "http://cdn/a.m3u8" and item.label == "Film"
    xbmcplugin.addDirectoryItems.assert_not_called()
    xbmcplugin.endOfDirectory.assert_called_once_with(plugin._handle, succeeded=False)


def test_page_without_a_stream_does_not_try_to_play(pages):
    pages({"7": movie_page(hls=None)})
    plugin.get_section("7", "false")
    played().assert_not_called()
    xbmcplugin.endOfDirectory.assert_called_once_with(plugin._handle, succeeded=False)


def test_unknown_page_type_lists_nothing(pages):
    pages({"7": {"data": {"pageType": None}}})
    plugin.get_section("7", "false")
    xbmcplugin.endOfDirectory.assert_called_once()
    assert listed_items() == []


@pytest.mark.parametrize(
    "items,expected",
    [
        ([("p?action=play&section=11", None, False)], "11"),
        ([("p?action=section&section=11&sub=marine", None, True)], None),  # a season/month folder
        ([("p?action=play&section=11", None, False)] * 2, None),
        ([("p?action=section&section=11&sub=false", None, True)], None),  # a show folder, not an episode
        ([], None),
    ],
)
def test_sole_episode(items, expected):
    assert plugin._sole_episode(items) == expected


# --- ordering -----------------------------------------------------------

def test_category_shows_are_listed_in_estonian_alphabetical_order():
    cat = fake_category({"Eesti": [
        [1, "Ülo", "", ""], [2, "Zebra", "", ""], [3, "Õun", "", ""], [4, "Aed", "", ""], [5, "Šokolaad", "", ""],
    ]})
    with mock.patch.object(plugin, "Category", return_value=cat):
        plugin.get_category("filmid", "Eesti")
    assert [i[1].label for i in listed_items()] == ["Aed", "Šokolaad", "Zebra", "Õun", "Ülo"]


def test_single_block_category_is_sorted_too():
    cat = fake_category({"Kõik": [[1, "Buss", "", ""], [2, "Aed", "", ""]]})
    with mock.patch.object(plugin, "Category", return_value=cat):
        plugin.get_category("sport")
    assert [i[1].label for i in listed_items()] == ["Aed", "Buss"]


def test_block_folders_keep_the_editorial_order():
    cat = fake_category({"Uued saated": [[1, "x", "", ""]], "Draama": [[2, "y", "", ""]], "Eesti": [[3, "z", "", ""]]})
    with mock.patch.object(plugin, "Category", return_value=cat):
        plugin.get_category("filmid")
    assert [dict(parse_qsl(u))["block"] for u in urls()] == ["Uued saated", "Draama", "Eesti"]


def test_episodes_keep_api_order_not_alphabetical(pages):
    eps = [dict(episode(i), subHeading=name, episode=n) for n, (i, name) in enumerate([(11, "Zeta"), (12, "Alfa"), (13, "Muna")], 1)]
    pages({"5": series_page([season(1, 100, eps)], "shortSeriesList")})
    plugin.get_section("5", "false")
    assert urls() == [
        "action=play&section=11",
        "action=play&section=12",
        "action=play&section=13",
    ]
    assert [i[1].label for i in listed_items()] == ["Zeta", "Alfa", "Muna"]


def test_search_results_keep_relevance_order():
    results = {"video": [{"id": 1, "heading": "Zebra"}, {"id": 2, "heading": "Aed"}], "audio": []}
    with mock.patch.object(plugin, "SearchHistory"), \
            mock.patch.object(plugin, "Search", return_value=fake_search(results=results)):
        plugin.do_search("kodu")
    labels = [i[1].label for i in listed_items()]
    assert labels.index("Zebra") < labels.index("Aed")


# --- episode labels -----------------------------------------------------

def test_episode_without_subtitle_is_labelled_by_number_and_carries_episode_info(pages):
    xbmcaddon.Addon.return_value.getLocalizedString.side_effect = lambda i: "Osa {}" if i == 30046 else "str%d" % i
    ep = {"id": 11, "heading": "Allo Allo!", "subHeading": "", "season": "2", "episode": "3"}
    pages({"5": series_page([season(1, 100, [ep, dict(ep, id=12, subHeading="Britid tulevad", episode="4")])], "shortSeriesList")})
    plugin.get_section("5", "false")
    labels = [i[1].label for i in listed_items()]
    assert labels == ["Osa 3", "Britid tulevad"]
    tag = listed_items()[0][1].getVideoInfoTag.return_value
    tag.setTitle.assert_called_once_with("Osa 3")
    tag.setMediaType.assert_called_once_with("episode")
    tag.setTvShowTitle.assert_called_once_with("Allo Allo!")
    tag.setEpisode.assert_called_once_with(3)
    tag.setSeason.assert_called_once_with(2)
    listed_items()[0][1].setInfo.assert_not_called()  # deprecated since Kodi 20
    xbmcplugin.setContent.assert_called_with(plugin._handle, "episodes")


def test_season_folder_listing_is_not_marked_as_episodes(pages):
    pages({"5": series_page([season(1, 100), season(2, 200)])})
    plugin.get_section("5", "false")
    xbmcplugin.setContent.assert_not_called()


# --- subtitles ----------------------------------------------------------

def page_with_external_subtitle():
    page = movie_page()
    page["data"]["mainContent"]["medias"][0]["subtitles"] = [{"srclang": "ET", "src": "https://s/447778_ET.vtt"}]
    return page


def play_with_playlist(pages, playlist):
    pages({"7": page_with_external_subtitle()})
    with mock.patch.object(plugin.helpers, "download_url", side_effect=playlist if isinstance(playlist, Exception) else None,
                           return_value=mock.Mock(text=playlist if isinstance(playlist, str) else "")):
        plugin.get_section("7", "false")
    return played().call_args[0][1]


def test_external_subtitle_is_skipped_when_the_stream_has_its_own(pages):
    item = play_with_playlist(pages, '#EXTM3U\n#EXT-X-MEDIA:TYPE=SUBTITLES,NAME="Eesti",LANGUAGE="et",DEFAULT=YES\n')
    item.setSubtitles.assert_not_called()


def test_external_subtitle_is_attached_when_the_stream_has_none(pages):
    item = play_with_playlist(pages, "#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1\nv.m3u8\n")
    item.setSubtitles.assert_called_once_with(["https://s/447778_ET.vtt"])


def test_external_subtitle_is_kept_when_the_playlist_cannot_be_read(pages):
    item = play_with_playlist(pages, RuntimeError("offline"))
    item.setSubtitles.assert_called_once_with(["https://s/447778_ET.vtt"])


# --- colours ------------------------------------------------------------

def test_colored_wraps_in_the_chosen_colour_or_leaves_text_plain():
    settings = {"colourCategory": "11", "colourSeason": "15"}
    with mock.patch.object(plugin.__settings__, "getSetting", side_effect=lambda key: settings[key]):
        assert plugin.colored("Filmid", "colourCategory") == "[COLOR yellow]Filmid[/COLOR]"
        assert plugin.colored("Hooaeg: 1", "colourSeason") == "Hooaeg: 1"


# --- live channels ------------------------------------------------------

def test_live_lists_every_tv_and_radio_channel():
    plugin.get_live()
    entries = listed_items()
    assert [e[1].label for e in entries] == [
        "ETV", "ETV2", "ETV+", "Vikerraadio", "Klassikaraadio", "Raadio 2", "Raadio 4", "Raadio Tallinn",
    ]
    assert entries[0][0].endswith("?action=play_live&channel=etv")
    assert entries[-1][0].endswith("?action=play_live&channel=raadiotallinn")
    assert all(e[2] is False for e in entries)  # playable items, not folders
    assert all(("IsPlayable", "true") in [c[0] for c in e[1].setProperty.call_args_list] for e in entries)
    xbmcplugin.endOfDirectory.assert_called_once()


def live_page(drm):
    media = {"src": "//live.err.ee/live/x.m3u8", "config": {"drm": drm}}
    return {"data": {"category": {"frontPage": [{"liveBlock": False}, {"liveBlock": True, "liveMedia": media}]}}}


TV_DRM = {
    "srcs": {"dash": "https://live.err.ee/etv/etv.isml/manifest.mpd", "hls": "https://live.err.ee/etv/etv.isml/master.m3u8"},
    "licenseServerUrls": {"widevine": "https://lic.test/AcquireLicense"},
    "jwt": "SECRET.JWT.TOKEN",
}


def resolved():
    call = xbmcplugin.setResolvedUrl.call_args[0]
    return call[1], call[2]


def test_tv_channel_plays_dash_with_the_widevine_licence(monkeypatch):
    from resources.lib.errlib import live

    monkeypatch.setattr(live, "get_json", lambda url, **kw: live_page(TV_DRM))
    with mock.patch.object(plugin, "is_helper") as helper:
        helper.check_inputstream.return_value = True
        helper.inputstream_addon = "inputstream.adaptive"
        plugin.play_live("etv")
    ok, item = resolved()
    assert ok is True
    assert re.fullmatch(r"https://live\.err\.ee/\d{14}/etv/etv\.isml/manifest\.mpd", item.path), item.path
    props = {c[0][0]: c[0][1] for c in item.setProperty.call_args_list}
    assert props["inputstream.adaptive.manifest_type"] == "mpd"
    assert props["inputstream.adaptive.license_key"] == "https://lic.test/AcquireLicense|X-AxDRM-Message=SECRET.JWT.TOKEN|R{SSM}|"


def test_the_licence_token_is_never_logged(monkeypatch):
    from resources.lib.errlib import live

    monkeypatch.setattr(live, "get_json", lambda url, **kw: live_page(TV_DRM))
    xbmc.log.reset_mock()
    with mock.patch.object(plugin, "is_helper"):
        plugin.play_live("etv")
    assert xbmc.log.called
    assert not any("SECRET" in str(c) for c in xbmc.log.call_args_list)


def test_tv_channel_without_widevine_inputstream_does_not_start(monkeypatch):
    from resources.lib.errlib import live

    monkeypatch.setattr(live, "get_json", lambda url, **kw: live_page(TV_DRM))
    with mock.patch.object(plugin, "is_helper") as helper:
        helper.check_inputstream.return_value = False
        plugin.play_live("etv")
    assert resolved()[0] is False


def test_radio_channel_plays_the_plain_hls_stream(monkeypatch):
    from resources.lib.errlib import live

    monkeypatch.setattr(live, "get_json", lambda url, **kw: live_page({"srcs": False, "jwt": "x"}))
    plugin.play_live("vikerraadio")
    ok, item = resolved()
    assert ok is True and item.path == "https://live.err.ee/live/vikerraadio.m3u8"
    props = {c[0][0]: c[0][1] for c in item.setProperty.call_args_list}
    assert props == {"inputstream": "inputstream.adaptive", "inputstream.adaptive.manifest_type": "hls"}


def test_unreadable_channel_page_falls_back_to_the_plain_stream(monkeypatch):
    from resources.lib.errlib import live

    def broken(url, **kw):
        raise RuntimeError("offline")

    monkeypatch.setattr(live, "get_json", broken)
    plugin.play_live("etv2")
    ok, item = resolved()
    assert ok is True and item.path == "https://live.err.ee/live/etv2.m3u8"


def test_unknown_live_channel_is_rejected():
    plugin.play_live("nope")
    assert resolved()[0] is False


def test_play_live_routes():
    with mock.patch.object(plugin, "play_live") as play_live:
        plugin.router("action=play_live&channel=etv")
    play_live.assert_called_once_with("etv")


def test_live_routes():
    with mock.patch.object(plugin, "get_live") as get_live:
        plugin.router("action=live")
    get_live.assert_called_once_with()


def test_session_id_is_inserted_before_the_path_and_varies():
    from resources.lib.errlib.live import with_session_id

    urls = {with_session_id("https://live.err.ee/etv2/etv2.isml/manifest.mpd?x=1") for _ in range(5)}
    assert len(urls) > 1
    assert all(re.fullmatch(r"https://live\.err\.ee/\d{14}/etv2/etv2\.isml/manifest\.mpd\?x=1", u) for u in urls)


def test_set_info_and_manifest_type_follow_the_kodi_version(monkeypatch):
    item = mock.MagicMock()
    monkeypatch.setattr(plugin, "KODI_MAJOR", 19)
    plugin.set_info(item, title="T", plot="P")
    item.setInfo.assert_called_once_with(type="Video", infoLabels={"title": "T", "plot": "P"})
    plugin.set_manifest_type(item, "hls")
    item.setProperty.assert_called_once_with("inputstream.adaptive.manifest_type", "hls")

    item = mock.MagicMock()
    monkeypatch.setattr(plugin, "KODI_MAJOR", 21)
    plugin.set_info(item, title="T")
    item.getVideoInfoTag.return_value.setTitle.assert_called_once_with("T")
    item.setInfo.assert_not_called()
    plugin.set_manifest_type(item, "hls")  # deprecated (auto-detected) from Kodi 21
    item.setProperty.assert_not_called()


# --- logging ------------------------------------------------------------

def logged(level_name):
    level = getattr(xbmc, level_name)
    return [c[0][0] for c in xbmc.log.call_args_list if c[0][1] == level]


def test_routine_tracing_is_debug_level_not_warning(monkeypatch):
    from resources.lib.errlib import live

    monkeypatch.setattr(live, "get_json", lambda url, **kw: live_page({"srcs": False}))
    plugin.router("action=play_live&channel=vikerraadio")
    assert any("route:" in m for m in logged("LOGDEBUG"))
    assert any("url=" in m for m in logged("LOGDEBUG"))
    assert xbmc.LOGWARNING not in [c[0][1] for c in xbmc.log.call_args_list]


def test_problems_stay_warnings(monkeypatch):
    from resources.lib.errlib import live

    plugin.play_live("nope")
    assert any("unknown channel" in m for m in logged("LOGWARNING"))

    monkeypatch.setattr(live, "get_json", lambda url, **kw: live_page(TV_DRM))
    with mock.patch.object(plugin, "is_helper") as helper:
        helper.check_inputstream.return_value = False
        plugin.play_live("etv")
    assert any("Widevine is not available" in m for m in logged("LOGWARNING"))


# --- watched state ------------------------------------------------------

def test_episode_entries_are_playable_items_so_kodi_can_track_watched(pages):
    pages({"5": series_page([season(1, 100, [episode(11), episode(12)])], "shortSeriesList")})
    plugin.get_section("5", "false")
    for _url, item, is_folder in listed_items():
        assert is_folder is False
        assert ("IsPlayable", "true") in [c[0] for c in item.setProperty.call_args_list]


def test_playing_an_entry_resolves_it_instead_of_starting_a_second_player(pages):
    pages({"7": movie_page(page_type="episode")})
    plugin.router("action=play&section=7")
    ok, item = resolved()
    assert ok is True and item.path == "http://cdn/a.m3u8"
    played().assert_not_called()  # xbmc.Player().play() would bypass Kodi's watched tracking


def test_playing_an_entry_without_a_stream_fails_cleanly(pages):
    pages({"7": movie_page(hls=None)})
    plugin.router("action=play&section=7")
    assert resolved()[0] is False
