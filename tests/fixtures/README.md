Recorded responses from `services.err.ee` (captured 2026-12-18), used by `tests/test_api_contract.py`.

Trimmed for size: the category has 3 blocks x 3 items, the series list ~20 items (the real one is ~3300
items / 2 MB). To refresh, fetch the same endpoints (see `resources/lib/errlib/`) and re-trim; check that
no `jwt` value is a real token before committing. `RUN_LIVE=1 uv run pytest tests/test_live_contract.py`
checks the real API still has the fields the addon uses.
