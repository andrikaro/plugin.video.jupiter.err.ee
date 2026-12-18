# coding: utf-8
from __future__ import unicode_literals

from . import helpers
from .constants import (
    CATEGORY_URL_OVERRIDES,
    DEFAULT_VERTICAL_PHOTO,
    EMPTYSTRING,
    ERR_API_BASEURL,
    ERR_API_VERSION,
)


def _is_session_block(block):
    """"Continue watching" style rows need a logged-in user, which we don't support."""
    return "userBasedTimeline" in block or "Jätka" in block.get("header", "")


class Category:
    def __init__(self, categoryid):
        self.domain = "jupiter.err.ee"
        slug = CATEGORY_URL_OVERRIDES.get(categoryid, categoryid)
        self.url = "{}{}/category/getByUrl?url={}&domain={}".format(
            ERR_API_BASEURL, ERR_API_VERSION, slug, self.domain
        )
        self.content = helpers.get_json(self.url)

    def get_categories(self):
        return [
            block["header"]
            for block in self.content["data"]["category"]["frontPage"]
            if not _is_session_block(block)
        ]

    def get_gategory_items(self, category=""):
        category_items = []

        for category_list in self.content["data"]["category"]["frontPage"]:
            if category_list["header"] == category:
                for category_list_items in category_list["data"]:
                    category_item = []
                    category_item.append(category_list_items["id"])
                    category_item.append(category_list_items["heading"])
                    try:
                        category_item.append(
                            category_list_items["photos"][0]["photoTypes"]["17"]["url"]
                        )
                    except (KeyError, IndexError):
                        try:
                            category_item.append(
                                category_list_items["verticalPhotos"][0][
                                    "photoUrlOriginal"
                                ]
                            )
                        except (KeyError, IndexError):
                            category_item.append(DEFAULT_VERTICAL_PHOTO)
                    try:
                        category_item.append(
                            helpers.strip_tags(category_list_items["lead"])
                        )
                    except (KeyError, IndexError):
                        category_item.append(EMPTYSTRING)
                    category_items.append(category_item)

        return category_items
