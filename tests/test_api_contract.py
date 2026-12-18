# coding: utf-8
"""Parse recorded real API responses (tests/fixtures) with the addon's own classes.

If ERR changes its payload shape, refresh the fixtures (see tests/fixtures/README.md) and
these tests show what the addon needs to adapt to. The opt-in live variant is in
test_live_contract.py.
"""
from resources.lib.errlib.category import Category
from resources.lib.errlib.content import Content
from resources.lib.errlib.menu import Menu
from resources.lib.errlib.search import Search

from .conftest import load_fixture


def test_menu_shape(api):
    api({"getMenuById": "menu.json"})
    items = Menu().get_menu_items()
    video = items[0]
    assert (video["name"], video["link"]) == ("Video", "/video")
    assert video["kids_count"] == len(video["kids"]) > 0
    for kid in video["kids"]:
        assert kid["name"] and kid["link"].startswith("/") and "kids_count" in kid


def test_category_shape(api):
    api({"category/getByUrl": "category_v-saated.json"})
    cat = Category("v-saated")
    headers = cat.get_categories()
    assert "Uued saated" in headers
    assert not any("Jätka" in h for h in headers)  # session based block is hidden
    for item_id, heading, image, plot in cat.get_gategory_items("Uued saated"):
        assert isinstance(item_id, int) and heading
        assert isinstance(image, str) and isinstance(plot, str)


def test_movie_page_shape(api):
    api({"getContentPageData": "content_movie.json"})
    c = Content(1608203800)
    assert c.get_page_type() == "movie"
    assert c.get_heading() == "10 aastat Eesti Laulu"
    assert c.get_hls().startswith("http://vod.err.ee/hls/") and c.get_hls().endswith(".m3u8")
    assert c.get_dash().endswith(".mpd")
    assert c.get_drm() is False
    assert c.get_photo().startswith("https://")
    assert c.get_subtitles("VA") is not None or c.get_subtitles("ET") is not None


def test_series_page_shape(api):
    api({"getContentPageData": "content_series.json"})
    c = Content(1609290683)
    assert c.get_page_type() == "series"
    assert c.get_seasonlist_type() == "shortSeriesList"
    seasons = c.get_season()
    assert seasons
    episodes = c.get_item_contents(seasons[0])
    assert episodes and all(c.get_item_id(e) is not None for e in episodes)
    assert c.get_item_heading(episodes[0])
    assert c.get_item_photo(episodes[0]).startswith("https://")


def test_search_shape(api):
    api({"getVodContents": "search_kodu.json"})
    s = Search(search_phrase="kodu")
    video, audio = s.get_response()
    assert video > 0 and audio > 0
    for result in s.get_results("video"):
        assert result["id"] and result["heading"]


def test_series_list_fixture_shape():
    items = load_fixture("series_list_video.json")["data"]["items"]
    assert {i["type"] for i in items} == {"show", "series", "movie"}
    for i in items:
        assert isinstance(i["id"], int) and i["heading"] and i["photos"][0]["photoUrlOriginal"]
