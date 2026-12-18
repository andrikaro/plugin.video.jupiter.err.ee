from .constants import ERR_API_BASEURL, ERR_API_VERSION
from .helpers import get_json


def _dig(obj, *path, **kwargs):
    """Walk nested dicts/lists, returning ``default`` (None) if any step is missing."""
    default = kwargs.get("default")
    for key in path:
        try:
            obj = obj[key]
        except (KeyError, TypeError, IndexError):
            return default
    return obj


class Content:
    def __init__(self, contentid):
        self.url = "{}{}/vodContent/getContentPageData?contentId={}".format(
            ERR_API_BASEURL, ERR_API_VERSION, contentid
        )
        # Pages carrying a DRM/JWT token are short-lived: never cache those.
        self.content = get_json(
            self.url,
            should_cache=lambda data: not _dig(data, "data", "mainContent", "medias", 0, "jwt"),
        )

    def _data(self, *path, **kwargs):
        return _dig(self.content, "data", *path, **kwargs)

    def _main(self, key, type="main"):
        return self._data(type + "Content", key)

    def _media(self, *path, **kwargs):
        return self._data("mainContent", "medias", 0, *path, **kwargs)

    def _media_url(self, kind):
        src = self._media("src", kind)
        return "http:" + src if src else None

    # --- page level -----------------------------------------------------

    def get_page_type(self):
        return self._data("pageType")

    def get_id(self, type="main"):
        return self._main("id", type)

    def get_heading(self, type="main"):
        return self._main("heading", type)

    def get_subheading(self, type="main"):
        return self._main("subHeading", type)

    def get_lead(self, type="main"):
        return self._main("lead", type)

    def get_body(self, type="main"):
        return self._main("body", type)

    def get_primary_category_id(self, type="main"):
        return self._main("primaryCategoryId", type)

    def has_next(self):
        return bool(self._data("nextContent"))

    def get_seasonlist_type(self):
        return self._data("seasonList", "type")

    def get_season(self):
        return self._data("seasonList", "items")

    # --- media ----------------------------------------------------------

    def get_media_type(self):
        return self._media("type")

    def get_hls(self):
        return self._media_url("hls")

    def get_dash(self):
        return self._media_url("dash")

    def get_file(self):
        return self._media_url("file")

    def get_subtitles(self, lang="ET"):
        for subtitle in self._media("subtitles", default=None) or []:
            if lang == _dig(subtitle, "srclang"):
                return _dig(subtitle, "src")
        return None

    def get_drm(self):
        return self._media("restrictions", "drm", default=False)

    def get_token(self):
        return self._media("jwt", default=False)

    def get_license_server(self, type="widevine"):
        return self._media("licenseServerUrl", type, default=False)

    # --- photos ---------------------------------------------------------

    def get_photo(self, type="main", size="original"):
        return self._data(type + "Content", "photos", 0, "photoUrlOriginal")

    def _photo_list(self, kind, type, size):
        path = (type + "Content", kind, 0)
        if size == "original":
            return self._data(*path + ("photoUrlOriginal",))
        return self._data(*path + ("photoTypes", size, "url"))

    def get_photo_vertical(self, type="main", size="original"):
        return self._photo_list("verticalPhotos", type, size)

    def get_photo_horizontal(self, type="main", size="original"):
        return self._photo_list("horizontalPhotos", type, size)

    # --- list items (seasons, months, episodes) -------------------------
    # These take a raw item dict from the API response.

    def get_item_id(self, item):
        return _dig(item, "id")

    def get_primaryid(self, item):
        return _dig(item, "firstContentId")

    get_item_primaryid = get_primaryid

    def get_items(self, item):
        return _dig(item, "items")

    def get_item_name(self, item):
        return _dig(item, "name")

    def get_item_contents(self, item):
        return _dig(item, "contents")

    def get_item_heading(self, item):
        return _dig(item, "heading")

    def get_item_subheading(self, item):
        return _dig(item, "subHeading")

    def get_item_episode(self, item):
        return _dig(item, "episode")

    def get_item_season(self, item):
        return _dig(item, "season")

    def get_item_public_start(self, item):
        return _dig(item, "publicStart")

    def get_item_schedule_start(self, item):
        return _dig(item, "scheduleStart")

    def get_item_photo_original(self, item):
        return _dig(item, "photos", 0, "photoUrlOriginal")

    def get_item_photo_horizontal(self, item):
        return _dig(item, "horizontalPhotos", 0, "photoUrlOriginal")

    def get_item_photo(self, item):
        horizontal = self.get_item_photo_horizontal(item)
        if horizontal is not None:
            return horizontal
        return self.get_item_photo_original(item)
