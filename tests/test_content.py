# coding: utf-8
from unittest import mock

import pytest

from resources.lib.errlib import content as content_module
from resources.lib.errlib.content import Content

MEDIA = {
    "type": "video",
    "src": {
        "hls": "//cdn.test/a.m3u8",
        "dash": "//cdn.test/a.mpd",
        "file": "//cdn.test/a.mp4",
    },
    "subtitles": [
        {"srclang": "ET", "src": "https://s.test/et.vtt"},
        {"srclang": "RU", "src": "https://s.test/ru.vtt"},
    ],
    "restrictions": {"drm": True},
    "jwt": "TOKEN",
    "licenseServerUrl": {"widevine": "https://lic.test"},
}

PAYLOAD = {
    "data": {
        "pageType": "series",
        "mainContent": {
            "id": 42,
            "heading": "Heading",
            "subHeading": "Sub",
            "lead": "Lead",
            "body": "<p>Body</p>",
            "primaryCategoryId": 7,
            "medias": [MEDIA],
            "photos": [{"photoUrlOriginal": "https://img.test/orig.jpg"}],
            "verticalPhotos": [
                {"photoUrlOriginal": "https://img.test/v.jpg", "photoTypes": {"17": {"url": "https://img.test/v17.jpg"}}}
            ],
            "horizontalPhotos": [
                {"photoUrlOriginal": "https://img.test/h.jpg", "photoTypes": {"5": {"url": "https://img.test/h5.jpg"}}}
            ],
        },
        "nextContent": {"id": 43},
        "seasonList": {"type": "seasonal", "items": [{"id": 1, "firstContentId": 100}]},
    }
}


def make(payload, fake_response):
    with mock.patch.object(content_module, "download_url", return_value=fake_response(payload)) as dl:
        c = Content(123)
    return c, dl


@pytest.fixture
def content(fake_response):
    return make(PAYLOAD, fake_response)[0]


@pytest.fixture
def empty(fake_response):
    return make({}, fake_response)[0]


def test_constructor_builds_url(fake_response):
    _, dl = make(PAYLOAD, fake_response)
    assert dl.call_args[0][0] == (
        "https://services.err.ee/api/v2/vodContent/getContentPageData?contentId=123"
    )


def test_basic_getters(content):
    assert content.get_page_type() == "series"
    assert content.get_id() == 42
    assert content.get_heading() == "Heading"
    assert content.get_subheading() == "Sub"
    assert content.get_lead() == "Lead"
    assert content.get_body() == "<p>Body</p>"
    assert content.get_primary_category_id() == 7
    assert content.get_seasonlist_type() == "seasonal"
    assert content.get_media_type() == "video"


def test_media_urls_get_scheme(content):
    assert content.get_hls() == "http://cdn.test/a.m3u8"
    assert content.get_dash() == "http://cdn.test/a.mpd"
    assert content.get_file() == "http://cdn.test/a.mp4"


def test_drm_fields(content):
    assert content.get_drm() is True
    assert content.get_token() == "TOKEN"
    assert content.get_license_server() == "https://lic.test"


def test_subtitles(content):
    assert content.get_subtitles("ET") == "https://s.test/et.vtt"
    assert content.get_subtitles("RU") == "https://s.test/ru.vtt"
    assert content.get_subtitles("VA") is None


def test_photos(content):
    assert content.get_photo() == "https://img.test/orig.jpg"
    assert content.get_photo_vertical() == "https://img.test/v.jpg"
    assert content.get_photo_vertical(size="17") == "https://img.test/v17.jpg"
    assert content.get_photo_horizontal() == "https://img.test/h.jpg"
    assert content.get_photo_horizontal(size="5") == "https://img.test/h5.jpg"


def test_has_next(content, empty):
    assert content.has_next() is True
    assert not empty.has_next()


def test_seasons(content):
    seasons = content.get_season()
    assert content.get_item_id(seasons[0]) == 1
    assert content.get_primaryid(seasons[0]) == 100
    assert content.get_item_primaryid(seasons[0]) == 100


@pytest.mark.parametrize(
    "getter",
    [
        "get_page_type", "get_id", "get_heading", "get_subheading", "get_lead", "get_body",
        "get_primary_category_id", "get_seasonlist_type", "get_media_type", "get_hls",
        "get_dash", "get_file", "get_subtitles", "get_photo", "get_photo_vertical",
        "get_photo_horizontal", "get_season",
    ],
)
def test_missing_data_returns_none(empty, getter):
    assert getattr(empty, getter)() is None


def test_missing_drm_data_is_falsy(empty):
    assert empty.get_drm() is False
    assert empty.get_token() is False
    assert empty.get_license_server() is False


ITEM = {
    "id": 9,
    "name": "March",
    "heading": "Show",
    "subHeading": "Ep sub",
    "episode": 3,
    "items": [1, 2],
    "contents": [{"id": 1}],
    "firstContentId": 55,
    "publicStart": 111,
    "scheduleStart": 222,
    "photos": [{"photoUrlOriginal": "orig"}],
    "horizontalPhotos": [{"photoUrlOriginal": "horiz"}],
}


def test_item_getters(content):
    assert content.get_item_id(ITEM) == 9
    assert content.get_item_name(ITEM) == "March"
    assert content.get_item_heading(ITEM) == "Show"
    assert content.get_item_subheading(ITEM) == "Ep sub"
    assert content.get_item_episode(ITEM) == 3
    assert content.get_items(ITEM) == [1, 2]
    assert content.get_item_contents(ITEM) == [{"id": 1}]
    assert content.get_item_public_start(ITEM) == 111
    assert content.get_item_schedule_start(ITEM) == 222


def test_item_photo_prefers_horizontal(content):
    assert content.get_item_photo(ITEM) == "horiz"
    assert content.get_item_photo_original(ITEM) == "orig"
    no_horizontal = {"photos": ITEM["photos"]}
    assert content.get_item_photo(no_horizontal) == "orig"


def test_item_getters_on_empty_item(content):
    for getter in (
        "get_item_id", "get_item_name", "get_item_heading", "get_item_subheading",
        "get_item_episode", "get_items", "get_item_contents", "get_item_photo",
        "get_item_public_start", "get_item_schedule_start", "get_primaryid",
    ):
        assert getattr(content, getter)({}) is None
