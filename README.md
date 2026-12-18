# Jupiter (jupiter.err.ee) for Kodi

A Kodi video addon for [Jupiter](https://jupiter.err.ee), the streaming portal of the Estonian public broadcaster ERR:
browse and search shows, series and films, and watch the live TV and radio channels.

> This is an unofficial addon, not affiliated with or endorsed by ERR. It uses the same undocumented API as the
> website, so ERR can change or block it at any time.

## Features

- **Browse** the Video sections (Saated, Sarjad, Filmid, Sport, Io, Raadioteater) and Audio; every category's blocks are
  shown as folders instead of one endless list, and shows are listed in Estonian alphabetical order.
- **Saated A-Ü**: an index of every show, grouped by first letter.
- **Search** with a search history.
- **Otse (live)**: ETV, ETV2, ETV+, Vikerraadio, Klassikaraadio, Raadio 2, Raadio 4 and Raadio Tallinn.
- **Episodes** are labelled with their own title or "Osa N" and carry season/episode info for the skin.
- **Subtitles** from the stream itself; the primary/secondary language settings apply when the stream has none.
- **DRM content** (Widevine) through `inputstream.adaptive` and `script.module.inputstreamhelper`.
- **Responses are cached** on disk according to ERR's `Cache-Control`, so browsing is fast and ERR is not asked twice.
- Settings for text colours (including "skin default"), image loading and subtitles.
- Translated into English, Estonian and Ukrainian.

## Requirements

- Kodi 19 (Matrix) or newer, Python 3.
- `script.module.inputstreamhelper`, `script.module.requests` and, for HLS/DRM playback, `inputstream.adaptive`
  (installed as dependencies / on demand).
- Widevine for encrypted programmes and live TV (the addon asks `inputstreamhelper` to set it up).
- Some content is only available from Estonia.

## Installation

Download the repository as a zip (the dev-only files are left out of it) and use *Add-ons → Install from zip file*,
or copy the addon folder to Kodi's `addons` directory.

## Development

The project uses [uv](https://docs.astral.sh/uv/):

```sh
uv sync                              # install the dev tools (pytest, ruff, requests)
uv run ruff check .                  # lint
uv run pytest                        # tests; the Kodi modules are stubbed, no Kodi needed
RUN_LIVE=1 uv run pytest tests/test_live_contract.py   # opt-in: check the assumptions against the real API
```

Layout:

| Path | What |
| --- | --- |
| `addon.py` | Tiny entry point (the addon checker limits its size); hands the URL to the router |
| `resources/lib/errlib/plugin.py` | The Kodi plugin: routing, listings, playback |
| `resources/lib/errlib/{menu,category,content,search,shows,live}.py` | One module per kind of ERR API data |
| `resources/lib/errlib/{helpers,cache,storage,collation,log}.py` | HTTP + cache, Estonian sort order, logging |
| `tests/` | Unit tests, recorded API fixtures (`tests/fixtures`) and live-API contract tests |

CI (GitHub Actions) runs ruff, the tests on Python 3.9 and 3.12 and
[kodi-addon-checker](https://github.com/xbmc/addon-check). A weekly workflow runs the live-API tests so API changes
are noticed. Routine tracing is logged at debug level; turn on Kodi's debug logging to see it.

## History and credits

This is a fork of [yllar/plugin.video.jupiter.err.ee](https://github.com/yllar/plugin.video.jupiter.err.ee) by
**Üllar Pajus**, who wrote the original addon (browsing, DRM playback, colours, images, search); thanks also to the
other contributors to that repository. This fork has been substantially reworked by **Andri Karo** with the help of
Claude (Anthropic).

## Changes compared to the original

### Fixes

- A movie, an episode or a one-episode series now starts playing when opened, instead of opening a folder holding one
  item that has to be clicked again; a single-season series no longer shows a pointless season folder.
- Category pages are no longer one endless list: their blocks are folders, with empty and "continue watching" blocks
  skipped. Shows are in Estonian alphabetical order (the A-Ü index used a plain `lower()` sort that put Õ, Ä, Ö, Ü,
  Š and Ž after Z).
- Episodes were all labelled with the series name; they now show their own title or "Osa N".
- Subtitles: the separately exported `.vtt` file (an "Unknown", often mis-timed track that Kodi preferred over the
  stream's own) is only attached when the stream has no subtitles of its own, and never twice.
- Robustness: real retries and timeouts for API requests, a stale-cache fallback when the network fails, safe encoding
  of search requests, router and search-history error handling, atomic writes of the search history.
- Kodi addon checker findings: solid icon, the missing `xbmc.python` dependency, and a minimal `addon.py` entry point.
- Menu type and session rows are derived from stable API fields instead of matching on names.
- Deprecated Kodi APIs (`setInfo`, the inputstream `manifest_type` property) are no longer used on Kodi versions that
  warn about them.

### New features

- **Otse (live)**: all ERR TV and radio channels, including Widevine-protected TV.
- Search history.
- "Saated A-Ü" letter index.
- On-disk cache of API responses, following ERR's `Cache-Control`.
- Episode info (season, episode, show title) for skins; "skin default" text colour; Ukrainian translation.
- Debug-level logging of routing and playback decisions.

### Project

- Unit tests with recorded API fixtures, opt-in live-API contract tests and a weekly live check.
- CI: ruff, tests on Python 3.9 and 3.12, kodi-addon-checker; dependencies managed with uv.
- The plugin code moved out of `addon.py` into a package; Python 2 and Kodi 18 support dropped (Kodi 19+ only).

## License

GPL-2.0, as declared by the original addon; see [LICENSE](LICENSE).
