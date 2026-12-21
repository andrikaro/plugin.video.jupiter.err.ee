"""The addon proper: routing and the directory listings. addon.py is just the Kodi entry point."""

import os
import sys
from urllib.parse import parse_qsl, urlencode

import inputstreamhelper
import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin

import resources.lib.errlib.helpers as helpers
from resources.lib.errlib.category import Category
from resources.lib.errlib.collation import sort_key
from resources.lib.errlib.content import Content
from resources.lib.errlib.live import CHANNELS, resolve
from resources.lib.errlib.log import debug, log
from resources.lib.errlib.menu import Menu, listing_type
from resources.lib.errlib.search import Search
from resources.lib.errlib.search_history import SearchHistory
from resources.lib.errlib.shows import letters, load_shows, shows_for

# Get the plugin url in plugin:// notation.
PATH = sys.argv[0]
# Get the plugin _handle as an integer number.
_handle = int(sys.argv[1])

FANART = "https://s.err.ee/photo/crop/2020/03/30/765343had90t16.png"

__settings__ = xbmcaddon.Addon(id="plugin.video.jupiter.err.ee")
ADDON = xbmcaddon.Addon()
PROTOCOL = "mpd"
DRM = "com.widevine.alpha"
MIME_TYPE = "application/dash+xml"
is_helper = inputstreamhelper.Helper(PROTOCOL, drm=DRM)


LIVE_MENU_LINKS = {"telekava"}  # the website's "Otse" menu entry


def build_url(action, **params):
    """Build a plugin:// URL; values are URL-encoded, action always comes first."""
    pairs = [("action", action)] + sorted(params.items())
    return PATH + "?" + urlencode(pairs)


def _kodi_major():
    try:
        return int(xbmc.getInfoLabel("System.BuildVersion").split(".")[0])
    except ValueError:
        return 19


KODI_MAJOR = _kodi_major()
_INFO_SETTERS = {
    "title": "setTitle",
    "plot": "setPlot",
    "mediatype": "setMediaType",
    "tvshowtitle": "setTvShowTitle",
    "episode": "setEpisode",
    "season": "setSeason",
}


def set_info(item, **labels):
    """Set video info on a ListItem. Kodi 20+ deprecates ListItem.setInfo() in favour of the info tag."""
    if KODI_MAJOR >= 20:
        tag = item.getVideoInfoTag()
        for key, value in labels.items():
            getattr(tag, _INFO_SETTERS[key])(value)
    else:
        item.setInfo(type="Video", infoLabels=labels)


def set_manifest_type(item, manifest_type):
    """inputstream.adaptive 21+ detects the manifest type itself and warns about this property."""
    if KODI_MAJOR < 21:
        item.setProperty("inputstream.adaptive.manifest_type", manifest_type)


def images_enabled():
    return __settings__.getSetting("enableImages") == "true"


def colour(setting):
    return helpers.get_colour(__settings__.getSetting(setting))


def colored(text, setting):
    """Wrap text in the colour chosen in settings; "skin default" leaves it plain."""
    name = colour(setting)
    return "[COLOR {}]{}[/COLOR]".format(name, text) if name else text


def set_art(item, image_url):
    """Apply a full art set, honouring the enableImages setting."""
    if image_url and images_enabled():
        item.setArt({"fanart": image_url, "poster": image_url, "icon": image_url})


def list_category():
    items = list()
    search_icon = os.path.join(ADDON.getAddonInfo("path"), "resources", "search.png")

    item = xbmcgui.ListItem(ADDON.getLocalizedString(30012))
    item.setArt({"fanart": search_icon, "poster": search_icon, "icon": search_icon})
    items.append((build_url("search_menu"), item, True))

    item = xbmcgui.ListItem(colored(ADDON.getLocalizedString(30048), "colourCategory"))
    item.setArt({"fanart": FANART, "poster": FANART, "icon": FANART})
    items.append((build_url("live"), item, True))

    for menuitem in Menu().get_menu_items():
        if menuitem["kids_count"] <= 0:
            continue
        item = xbmcgui.ListItem(colored(menuitem["name"], "colourCategory"))
        item.setArt({"fanart": FANART, "poster": FANART, "icon": FANART})
        items.append(
            (
                build_url("category", category=menuitem["link"].replace("/", "")),
                item,
                False,
            )
        )
        for sub_item in menuitem["kids"]:
            if sub_item["link"].strip("/") in LIVE_MENU_LINKS:
                continue  # "Otse" has no shows: it is the live channel list above
            if sub_item["kids_count"] < 2:  # Audio submenu has Järjejutud as kid
                item = xbmcgui.ListItem(" {}".format(sub_item["name"]))
                item.setArt({"fanart": FANART})
                items.append(
                    (
                        build_url("category", category=sub_item["link"].replace("/", "")),
                        item,
                        True,
                    )
                )
        # Inject extra item: A-Ü index of everything in this section
        show_type = listing_type(menuitem)
        if show_type:
            item = xbmcgui.ListItem(" Saated A-Ü")
            item.setArt({"fanart": FANART})
            items.append((build_url("listing", category=show_type), item, True))
    xbmcplugin.addDirectoryItems(_handle, items)
    xbmcplugin.endOfDirectory(_handle)


def get_live():
    """All live TV and radio channels. Clicking one resolves its stream at that moment (play_live)."""
    debug("live: listing {} channels".format(len(CHANNELS)))
    items = list()
    for channel in CHANNELS:
        item = xbmcgui.ListItem(channel.name)
        set_art(item, channel.image)
        set_info(item, title=channel.name)
        item.setProperty("IsPlayable", "true")
        items.append((build_url("play_live", channel=channel.id), item, False))
    xbmcplugin.addDirectoryItems(_handle, items)
    xbmcplugin.endOfDirectory(_handle)


def play_live(channel_id):
    """Resolve and start one live channel (clear HLS for radio, DASH + Widevine for TV)."""
    channel = next((c for c in CHANNELS if c.id == channel_id), None)
    if channel is None:
        log("live: unknown channel {!r}".format(channel_id))
        return xbmcplugin.setResolvedUrl(_handle, False, xbmcgui.ListItem())
    stream = resolve(channel)
    debug("live {}: url={} drm={}".format(channel.id, stream.url, stream.drm))
    item = xbmcgui.ListItem(channel.name, path=stream.url)
    set_art(item, channel.image)
    set_info(item, title=channel.name)
    item.setContentLookup(False)
    if stream.drm:
        helper_ok = is_helper.check_inputstream()
        debug("live {}: widevine inputstream available={}".format(channel.id, helper_ok))
        if not helper_ok:
            log("live {}: Widevine is not available, cannot play the encrypted stream".format(channel.id))
            return xbmcplugin.setResolvedUrl(_handle, False, xbmcgui.ListItem())
        item.setMimeType(MIME_TYPE)
        item.setProperty("inputstream", is_helper.inputstream_addon)
        set_manifest_type(item, PROTOCOL)
        item.setProperty("inputstream.adaptive.license_type", DRM)
        item.setProperty(
            "inputstream.adaptive.license_key",
            stream.license_server + "|X-AxDRM-Message=" + stream.token + "|R{SSM}|",
        )
    else:
        item.setMimeType("application/vnd.apple.mpegurl")
        item.setProperty("inputstream", "inputstream.adaptive")
        set_manifest_type(item, "hls")
    xbmcplugin.setResolvedUrl(_handle, True, item)


def search_menu():
    """Display search menu with history entries and new search option"""
    items = list()
    search_history = SearchHistory()
    history = search_history.get_history()

    # Add "New Search" option at the top
    search_icon = os.path.join(ADDON.getAddonInfo("path"), "resources", "search.png")
    item = xbmcgui.ListItem(ADDON.getLocalizedString(30019))  # "New Search"
    item.setArt({"fanart": search_icon, "poster": search_icon, "icon": search_icon})
    items.append((build_url("search"), item, True))

    # Add history entries
    for entry in history:
        query = entry["query"]
        item = xbmcgui.ListItem(query)
        item.setArt({"fanart": FANART})

        # Add context menu for deleting individual entry
        context_menu = [
            (
                ADDON.getLocalizedString(30015),  # "Delete from history"
                "RunPlugin({})".format(build_url("delete_history", query=query)),
            )
        ]
        item.addContextMenuItems(context_menu)

        items.append(
            (
                build_url("search", query=query),
                item,
                True,
            )
        )

    # Add "Clear History" option at the bottom (only if history exists)
    if history:
        clear_text = ADDON.getLocalizedString(30020) or "Clear History"
        item = xbmcgui.ListItem("[COLOR red]{}[/COLOR]".format(clear_text))
        item.setArt({"fanart": FANART})
        items.append((build_url("clear_history"), item, True))

    xbmcplugin.addDirectoryItems(_handle, items)
    xbmcplugin.endOfDirectory(_handle)


def get_search_string():
    kb = xbmc.Keyboard("", ADDON.getLocalizedString(30013))
    kb.doModal()
    if not kb.isConfirmed():
        return
    query = kb.getText()
    return query


def do_search(query=None):
    # Get query from user input if not provided
    if query is None:
        query = get_search_string()

    # User cancelled the dialog: close the (empty) directory cleanly
    if not query:
        xbmcplugin.endOfDirectory(_handle, succeeded=False)
        return

    SearchHistory().add_entry(query)

    search = Search(search_phrase=query)
    totals = search.get_response() or (0, 0)
    items = list()
    for content_type, total in zip(("video", "audio"), totals):
        item = xbmcgui.ListItem(
            colored(
                "{} {}: {}".format(content_type.capitalize(), ADDON.getLocalizedString(30014), total),
                "colourCategory",
            )
        )
        item.setArt({"fanart": FANART})
        items.append((PATH + "", item, False))
        for result in search.get_results(content_type=content_type) or []:
            item = xbmcgui.ListItem(result["heading"])
            item.setArt({"fanart": FANART})
            items.append(
                (
                    build_url("section", section=result["id"], sub="false"),
                    item,
                    True,
                )
            )

    xbmcplugin.addDirectoryItems(_handle, items)
    xbmcplugin.endOfDirectory(_handle)


def clear_search_history():
    """Clear all search history with user confirmation"""
    dialog = xbmcgui.Dialog()

    # Get localized strings
    title = ADDON.getLocalizedString(30016)  # "Clear Search History"
    message = ADDON.getLocalizedString(
        30017
    )  # "Are you sure you want to clear all search history?"

    # Show confirmation dialog
    confirmed = dialog.yesno(title, message)

    if confirmed:
        # Clear the history
        search_history = SearchHistory()
        search_history.clear()

        # Get notification strings
        notif_title = ADDON.getLocalizedString(30016) or "Clear Search History"
        notif_message = ADDON.getLocalizedString(30018) or "Search history cleared"

        # Show success notification
        dialog.notification(notif_title, notif_message, xbmcgui.NOTIFICATION_INFO, 3000)

    # Refresh the container to update the menu
    xbmc.executebuiltin("Container.Refresh")


def delete_history_entry(query):
    """Delete a specific search history entry"""
    search_history = SearchHistory()
    search_history.remove_entry(query)

    # Refresh the container to update the menu
    xbmc.executebuiltin("Container.Refresh")


def get_category(categorykey, block=None):
    """Two levels: the category's blocks ("Eesti", "Draama", ...) as folders, then one block's shows.

    A page can carry 10+ blocks of up to 70 shows, so listing everything at once makes the later
    blocks unreachable. A category with a single block skips straight to its shows.
    """
    categories = Category(categorykey)
    headers = categories.get_categories()
    if block is None and len(headers) > 1:
        items = list()
        for header in headers:
            item = xbmcgui.ListItem(
                "{} ({})".format(colored(header, "colourCategory"), categories.count_items(header))
            )
            items.append((build_url("category", category=categorykey, block=header), item, True))
    else:
        items = list()
        for header in [block] if block is not None else headers:
            # Shows are listed alphabetically (Estonian order); episode lists elsewhere keep API order.
            shows = sorted(categories.get_gategory_items(header), key=lambda show: sort_key(show[1]))
            for item_id, heading, image_url, plot in shows:
                item = xbmcgui.ListItem(heading)
                set_art(item, image_url)
                set_info(item, title=heading, plot=plot)
                items.append((build_url("section", section=item_id, sub="false"), item, True))
    xbmcplugin.addDirectoryItems(_handle, items)
    xbmcplugin.endOfDirectory(_handle)


def _season_items(data, season_type):
    """List entries for a series (seasons, with months or episodes beneath).

    The "Hooaeg" folders only exist to switch between seasons, so a single season gets none.
    """
    items = list()
    seasons = data.get_season() or []
    for season in seasons:
        if len(seasons) > 1 and data.get_item_id(season) is not None:
            item = xbmcgui.ListItem(
                colored("Hooaeg: {}".format(data.get_item_id(season)), "colourSeason")
            )
            items.append(
                (
                    build_url("section", section=data.get_primaryid(season), sub="marine"),
                    item,
                    True,
                )
            )

        if season_type == "monthly":
            items.extend(_month_items(data, season))
        elif (
            season_type in ("seasonal", "shortSeriesList")
            and data.get_item_contents(season) is not None
        ):
            items.extend(_episode_items(data, season))
    return items


def _month_items(data, season):
    items = list()
    for month in data.get_items(season):
        item = xbmcgui.ListItem(
            " " + colored(data.get_item_name(month), "colourCategory")
        )
        items.append(
            (
                build_url("section", section=data.get_item_primaryid(month), sub="marine"),
                item,
                True,
            )
        )
        for day in data.get_item_contents(month) or []:
            title = data.get_item_heading(day)
            if (data.get_item_episode(day) or 0) > 0:
                title = "{} {}".format(title, data.get_item_episode(day))
            # no plot, use on-air date // TODO find something else instead
            plot = helpers.convert_timestamp(data.get_item_schedule_start(day))

            item = xbmcgui.ListItem("  {}".format(title))
            set_art(item, data.get_item_photo(day))
            set_info(item, title=title, plot=plot, mediatype="episode")
            items.append(_playable_entry(data.get_item_id(day), item))
    return items


def _playable_entry(section, item):
    """List entry that plays when clicked. Being a real playable item (not a folder that auto-plays),
    Kodi tracks it in its video database: watched marks, resume points and the overlay all work."""
    item.setProperty("IsPlayable", "true")
    return build_url("play", section=section), item, False


def _as_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _episode_items(data, season):
    """Episode entries. The label is the episode's own title, or "Osa N" when it has none (the API's
    heading is just the series name, identical for every episode); the skin gets the season and
    episode numbers and the show title as proper episode info, so it can show them as it sees fit."""
    items = list()
    for episode in data.get_item_contents(season):
        subheading = data.get_item_subheading(episode)
        number = _as_int(data.get_item_episode(episode))
        if subheading is not None and len(subheading.strip()) > 2:
            title = subheading.strip()
        elif number is not None:
            title = ADDON.getLocalizedString(30046).format(number)
        else:
            title = data.get_item_heading(episode) or ""

        item = xbmcgui.ListItem(title)
        info = {"title": title, "mediatype": "episode"}
        if data.get_item_heading(episode):
            info["tvshowtitle"] = data.get_item_heading(episode)
        if number is not None:
            info["episode"] = number
        season_number = _as_int(data.get_item_season(episode))
        if season_number is not None:
            info["season"] = season_number
        set_info(item, **info)
        set_art(item, data.get_item_photo(episode))
        items.append(_playable_entry(episode["id"], item))
    return items


def _has_embedded_subtitles(manifest_url):
    """True if the HLS master playlist already carries subtitle tracks.

    ERR streams normally include the Estonian track in the manifest (correctly timed). Adding the
    separately exported .vtt file on top gives a second, often mis-timed "Unknown" track that Kodi
    prefers over the embedded one, so external files are only a fallback.
    """
    try:
        playlist = helpers.download_url(manifest_url, retries=1, timeout=5).text
    except Exception:  # offline/blocked: keep the external files
        return False
    return "TYPE=SUBTITLES" in playlist


def _playable_item(data):
    """Build the ListItem (with stream/DRM/subtitle properties) for a movie or episode."""
    languages = [
        helpers.get_subtitle_language(__settings__.getSetting("primaryLanguage")),
        helpers.get_subtitle_language(__settings__.getSetting("secondaryLanguage")),
    ]
    title = data.get_heading()
    video = data.get_hls()
    plot = helpers.strip_tags(data.get_body())
    drm = data.get_drm()

    # we can play DRM content
    if drm:
        token = data.get_token()
        license_server = data.get_license_server()
        video = data.get_dash()

    item = xbmcgui.ListItem(title, path=video)
    set_art(item, data.get_photo())
    set_info(item, title=title, plot=plot)

    helper = inputstreamhelper.Helper("hls")
    if __settings__.getSetting("isa") == "true" and helper.check_inputstream():
        item.setProperty("inputstream", "inputstream.adaptive")
        set_manifest_type(item, "hls")
        item.setProperty("IsPlayable", "True")
        item.setProperty("isFolder", "False")
    if drm and is_helper.check_inputstream():
        item.setContentLookup(False)
        item.setMimeType(MIME_TYPE)
        item.setProperty("inputstream", is_helper.inputstream_addon)
        set_manifest_type(item, PROTOCOL)
        item.setProperty("inputstream.adaptive.license_type", DRM)
        item.setProperty(
            "inputstream.adaptive.license_key",
            license_server + "|X-AxDRM-Message=" + token + "|R{SSM}|",
        )
    if drm or not _has_embedded_subtitles(video):
        subtitles = [data.get_subtitles(language) for language in languages]
        item.setSubtitles(list(dict.fromkeys(sub for sub in subtitles if sub is not None)))  # primary == secondary is common
    return video, item


def _sole_episode(items):
    """Section id if the listing is a single episode/show link, else None.

    Season and month folders (sub=marine) are navigation, not content, so they never count.
    """
    if len(items) != 1:
        return None
    params = dict(parse_qsl(items[0][0].split("?", 1)[-1]))
    if params.get("action") == "play":
        return params["section"]
    return None


def _autoplay(video, item):
    """Start playback right away and leave the folder the user clicked from on screen."""
    xbmc.Player().play(video, item)
    xbmcplugin.endOfDirectory(_handle, succeeded=False)


def get_section(section, sub="", _descend=True):
    """Open a show/series/movie page. A page that holds just one thing to play plays it, instead of
    making the user enter a folder to click the same single item again."""
    data = Content(section)
    items = list()

    content_type = data.get_page_type()
    if content_type == "series" or sub == "marine":
        items = _season_items(data, data.get_seasonlist_type())
        episode = _sole_episode(items)
        if episode and _descend:  # one episode in the whole series: go and play it
            return get_section(episode, "false", _descend=False)
    elif content_type in ("movie", "episode"):
        video, item = _playable_item(data)
        if video:
            return _autoplay(video, item)
        log("No playable stream for content {}".format(section))
        return xbmcplugin.endOfDirectory(_handle, succeeded=False)
    if any("action=play&" in entry[0] for entry in items):
        xbmcplugin.setContent(_handle, "episodes")  # lets skins lay the list out as episodes
    xbmcplugin.addDirectoryItems(_handle, items)
    xbmcplugin.endOfDirectory(_handle)


def play_content(section):
    """Start one movie/episode from a playable list entry (resolved, so Kodi keeps its watched state)."""
    data = Content(section)
    if data.get_page_type() in ("movie", "episode"):
        video, item = _playable_item(data)
        if video:
            debug("play {}: {}".format(section, video))
            return xbmcplugin.setResolvedUrl(_handle, True, item)
    log("No playable stream for content {}".format(section))
    xbmcplugin.setResolvedUrl(_handle, False, xbmcgui.ListItem())


def get_all_shows(type, letter=None):
    """Letter index of all shows, or the shows under one letter."""
    shows = load_shows(type)
    items = list()
    if letter is None:
        for bucket, count in letters(shows):
            item = xbmcgui.ListItem("{} ({})".format(bucket, count))
            item.setArt({"fanart": FANART})
            items.append((build_url("listing", category=type, letter=bucket), item, True))
    else:
        for show in shows_for(shows, letter):
            item = xbmcgui.ListItem(show["heading"])
            set_art(item, show["image"])
            items.append((build_url("section", section=show["id"], sub="false"), item, True))
    xbmcplugin.addDirectoryItems(_handle, items)
    xbmcplugin.endOfDirectory(_handle)


def router(paramstring):
    # parse_qsl already URL-decodes values, so no further unquoting is needed.
    params = dict(parse_qsl(paramstring))
    debug("route: {}".format(paramstring or "(main menu)"))
    if not params:
        list_category()
        return

    action = params.get("action")
    if action == "category":
        get_category(params["category"], params.get("block"))
    elif action == "section":
        get_section(params["section"], params["sub"])
    elif action == "play":
        play_content(params["section"])
    elif action == "listing":
        get_all_shows(params["category"], params.get("letter"))
    elif action == "search":
        do_search(params.get("query") or None)
    elif action == "live":
        get_live()
    elif action == "play_live":
        play_live(params["channel"])
    elif action == "search_menu":
        search_menu()
    elif action == "clear_history":
        clear_search_history()
    elif action == "delete_history":
        delete_history_entry(params.get("query", ""))
    else:
        raise ValueError("Invalid paramstring: {0}!".format(paramstring))
