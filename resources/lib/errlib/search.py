# coding: utf-8
import json

try:
    from urllib.parse import quote
except ImportError:
    from urllib import quote

from .constants import ERR_API_BASEURL
from .helpers import download_url


class Search:
    def __init__(self, search_type='', search_phrase=''):
        options = json.dumps({
            "total": 0, "page": 1, "limit": 50, "offset": 0,
            "category": 3905, "phrase": search_phrase, "publicStart": "",
            "publicEnd": "", "timeFromSchedule": False,
            "types": ["media"], "viewTypes": ["episode", "movie"],
        }, separators=(",", ":"))
        self.url = '%ssearch/getVodContents/?type=%s&options=%s' % (
            ERR_API_BASEURL, search_type, quote(options, safe=''))
        self.content = download_url(self.url).json()

    def get_response(self):
        try:
            return self.content['video']['totalFound'], self.content['audio']['totalFound']
        except (KeyError, TypeError):
            return None

    def get_results(self, content_type='video'):
        try:
            return self.content[content_type]['contents']
        except (KeyError, TypeError):
            return None
