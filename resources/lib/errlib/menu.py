# coding: utf-8
from .constants import ERR_API_BASEURL, ERR_API_VERSION
from .helpers import get_json


class Menu:
    def __init__(self, menuid=555):
        self.url = '{}{}/menu/getMenuById?menuId={}'.format(ERR_API_BASEURL,
                                                            ERR_API_VERSION, menuid)
        self.content = get_json(self.url)

    def get_menu_items(self):
        return self.content['data']['items']


def listing_type(menuitem):
    """API ``type`` for a top-level menu entry, from its link ("/video" -> "video").

    Returns None for external links such as "//eestiraadio.err.ee", which have no
    series listing on this API.
    """
    link = menuitem.get("link", "").strip("/")
    return link if link and "." not in link else None
