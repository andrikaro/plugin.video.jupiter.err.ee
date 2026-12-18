import glob
import re

import pytest

FILES = sorted(glob.glob("resources/language/*/strings.po"))


def entries(path):
    text = open(path, encoding="utf-8").read()
    pattern = r'msgctxt "#(\d+)"\nmsgid "(.*)"\nmsgstr "(.*)"'
    return {i: (msgid, msgstr) for i, msgid, msgstr in re.findall(pattern, text)}


def test_ukrainian_is_shipped():
    assert any("uk_ua" in f for f in FILES)


@pytest.mark.parametrize("path", FILES)
def test_every_language_defines_the_same_string_ids(path):
    reference = entries("resources/language/resource.language.en_gb/strings.po")
    assert set(entries(path)) == set(reference)


@pytest.mark.parametrize("path", [f for f in FILES if "uk_ua" in f or "et_ee" in f])
def test_translations_are_filled_and_keep_placeholders(path):
    for string_id, (msgid, msgstr) in entries(path).items():
        assert msgstr, string_id
        assert msgid.count("{}") == msgstr.count("{}"), string_id
        assert msgid.count("[COLOR") == msgstr.count("[COLOR"), string_id
