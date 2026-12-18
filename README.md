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
- **Plays straight away**: a movie, an episode or a one-episode series starts playing instead of opening a folder with a
  single item; a single-season series has no season folder.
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
other contributors to that repository.

This fork keeps the original's behaviour and has been substantially reworked by **Andri Karo** with the help of
Claude (Anthropic). The changes, roughly in order:

- Tests first: characterisation tests for the original code before anything was changed.
- Search history, hardened (atomic writes, error handling) and tested.
- A refactor: the plugin code moved out of `addon.py` into a package, duplicated code and string-matching on names
  replaced by stable API fields, the API client wrapped with retries, timeouts and a disk cache that follows
  `Cache-Control`.
- Recorded API fixtures and contract tests (plus a weekly live check), because ERR's API is undocumented.
- The A-Ü letter index (the API has no pagination, so it is paged on the client).
- CI with linting, tests and the Kodi addon checker; uv for dependency management.
- Python 2 and Kodi 18 support dropped.
- Navigation: category blocks as folders, auto-play of single items, Estonian alphabetical order, descriptive episode
  labels, a subtitle fix, skin-default colours, Ukrainian translation.
- Live TV and radio ("Otse"), including Widevine playback of the TV channels.

## License

The original addon declares **GPL-2.0** (`<license>GPLv2</license>` in `addon.xml`). As a derivative work, this
fork stays under the same license; see [LICENSE](LICENSE). Copyright of the original code remains with its author, and
the modifications are by their respective authors.
