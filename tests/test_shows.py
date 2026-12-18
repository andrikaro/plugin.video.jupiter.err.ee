import pytest

from resources.lib.errlib import shows
from resources.lib.errlib.shows import bucket_for, letters, load_shows, shows_for


@pytest.mark.parametrize(
    "heading,bucket",
    [
        ("Aktuaalne kaamera", "A"),
        ("õhtu", "Õ"),
        ("Ülemiste", "Ü"),
        ('"Laine" laulab laevalael', "L"),  # leading quote is ignored
        ("  ... Vaikus", "V"),
        ("10 aastat Eesti Laulu", "0-9"),
        ("Šotimaa", "Š"),
        ("Élan", "E"),  # accents outside the Estonian alphabet fold to the base letter
        ("???", "#"),
        ("", "#"),
        ("日本", "#"),
    ],
)
def test_bucket_for(heading, bucket):
    assert bucket_for(heading) == bucket


def raw(i, heading, photo=True):
    return {"id": i, "heading": heading, "photos": [{"photoUrlOriginal": "img%d" % i}] if photo else []}


def test_reduce_dedups_and_slims():
    out = shows._reduce([raw(2, "banaan"), raw(1, "Apelsin"), raw(2, "banaan"), raw(3, "", True), raw(4, "Cola", False)])
    assert [s["heading"] for s in out] == ["banaan", "Apelsin", "Cola"]  # API order kept, sorted on display
    assert out[1] == {"id": 1, "heading": "Apelsin", "image": "img1"}
    assert out[2]["image"] is None


def test_letters_follow_estonian_alphabet_and_count():
    items = shows._reduce([raw(1, "Zebra"), raw(2, "Tiiger"), raw(3, "Õun"), raw(4, "Ülo"), raw(5, "Aed"),
                           raw(6, "1 aasta"), raw(7, "Äri"), raw(8, "Aken")])
    assert letters(items)[:2] == [("0-9", 1), ("A", 2)]
    order = [b for b, _ in letters(items)]
    assert order.index("Z") < order.index("T") < order.index("Õ") < order.index("Ä") < order.index("Ü")


def test_shows_for_bucket_is_sorted():
    items = shows._reduce([raw(2, "Aken"), raw(1, "Aed"), raw(3, "Buss")])
    assert [s["heading"] for s in shows_for(items, "A")] == ["Aed", "Aken"]
    assert shows_for(items, "Q") == []


def test_load_shows_fetches_once_then_uses_cache(api):
    requested = api({"getSeriesData": "series_list_video.json"})
    first = load_shows("video")
    second = load_shows("video")
    assert first == second and len(requested) == 1
    assert len({s["id"] for s in first}) == len(first)  # fixture contains a duplicate id
    assert set(first[0]) == {"id", "heading", "image"}
    assert requested[0].endswith("/series/getSeriesData?type=video")


def test_load_shows_uses_long_timeout(monkeypatch):
    seen = {}

    def fake_download(url, **kw):
        seen.update(kw)
        raise RuntimeError("stop")

    monkeypatch.setattr(shows, "download_url", fake_download)
    with pytest.raises(RuntimeError):
        load_shows("video")
    assert seen["timeout"] >= 60  # the cold full list takes ~15 s


def test_load_shows_falls_back_to_stale_cache(api, monkeypatch):
    api({"getSeriesData": "series_list_video.json"})
    now = [1000.0]
    monkeypatch.setattr(shows.cache.time, "time", lambda: now[0])
    good = load_shows("video")
    now[0] += shows.CACHE_TTL + 1
    monkeypatch.setattr(shows, "download_url", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down")))
    assert load_shows("video") == good
