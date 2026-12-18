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
