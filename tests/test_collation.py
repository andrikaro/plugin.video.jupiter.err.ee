import pytest

from resources.lib.errlib.collation import ALPHABET, sort_key


def ordered(titles):
    return sorted(titles, key=sort_key)


def test_estonian_alphabet_order():
    letters = list("ZYXWÜÕÖÄVUTŠSRQPONMLKJIHGFEDCBAŽ")
    assert "".join(ordered(letters)) == ALPHABET


def test_special_letters_are_not_sorted_by_code_point():
    # by code point Õ/Ä/Ö/Ü/Š/Ž all land after Z
    assert ordered(["Zebra", "Šokolaad", "Sinine", "Tuul", "Õun", "Wiki", "Äri", "Ülo", "Xenon", "Ööbik"]) == [
        "Sinine", "Šokolaad", "Zebra", "Tuul", "Wiki", "Õun", "Äri", "Ööbik", "Ülo", "Xenon",
    ]


def test_case_is_ignored():
    assert ordered(["banaan", "Apelsin", "Äpp", "aed"]) == ["aed", "Apelsin", "banaan", "Äpp"]


def test_leading_quotes_and_punctuation_are_skipped():
    assert ordered(['"Pealtnägija" fenomen', "Laine", '"Laine" laulab laevalael', "...Maa"]) == [
        "Laine", '"Laine" laulab laevalael', "...Maa", '"Pealtnägija" fenomen',
    ]


def test_numbers_compare_numerically_and_come_before_letters():
    assert ordered(["Hooaeg 10", "Hooaeg 2", "Aed", "100 000 minutit", "10 aastat"]) == [
        "10 aastat", "100 000 minutit", "Aed", "Hooaeg 2", "Hooaeg 10",
    ]


def test_shorter_title_sorts_before_longer_one_with_the_same_start():
    assert ordered(["Kaamera uudised", "Kaamera", "Kaamel"]) == ["Kaamel", "Kaamera", "Kaamera uudised"]


def test_foreign_accents_only_break_ties():
    assert ordered(["Etv", "Ella", "Élan", "Eesti"]) == ["Eesti", "Élan", "Ella", "Etv"]  # base spelling decides first
    assert ordered(["Élan", "Elan"]) == ["Elan", "Élan"]


@pytest.mark.parametrize("odd", ["", None, "   ", '""'])
def test_empty_or_odd_titles_do_not_crash_and_sort_first(odd):
    assert ordered(["Aed", odd])[0] == odd
