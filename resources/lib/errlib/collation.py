"""Estonian alphabetical ordering for titles.

Python's default string sort puts "Ä", "Õ", "Š" and friends after "Z" by code point, and Kodi skins may
sort by locale; Estonian order is: A B C D E F G H I J K L M N O P Q R S Š Z Ž T U V W Õ Ä Ö Ü X Y.
Titles also start with quotes ("Laine" laulab ...) and contain numbers ("Hooaeg 2" before "Hooaeg 10").
"""
import re
import unicodedata

ALPHABET = "ABCDEFGHIJKLMNOPQRSŠZŽTUVWÕÄÖÜXY"
_RANK = {letter: index for index, letter in enumerate(ALPHABET)}

# Order of token kinds: spaces and punctuation, then numbers, then letters.
_OTHER, _NUMBER, _LETTER = 0, 1, 2
_TOKENS = re.compile(r"\d+|\s+|.", re.UNICODE)


def letter_rank(char):
    """(position in the Estonian alphabet, accent flag) for a letter, or None for non-letters.

    A letter outside the alphabet that is an accented form of one inside it ("É") sorts right
    after its base letter.
    """
    upper = char.upper()
    if upper in _RANK:
        return _RANK[upper], 0
    base = unicodedata.normalize("NFD", upper)[0]
    if base in _RANK:
        return _RANK[base], 1
    return None


def sort_key(title):
    """Key for sorting titles in Estonian alphabetical order, ignoring case.

    Leading quotes, dashes etc. are skipped so '"Laine" laulab' sorts under L, and runs of digits
    compare as numbers. Foreign accents ("É") only break ties once the base spelling is equal.
    """
    text = (title or "").lstrip()
    start = next((i for i, char in enumerate(text) if char.isalnum()), len(text))
    primary, accents = [], []
    for token in _TOKENS.findall(text[start:]):
        if token.isdigit():
            primary.append((_NUMBER, int(token)))
            accents.append(0)
        elif token.isspace():
            primary.append((_OTHER, 0))
            accents.append(0)
        else:
            rank = letter_rank(token)
            primary.append((_LETTER, rank[0]) if rank else (_OTHER, ord(token)))
            accents.append(rank[1] if rank else 0)
    return primary, accents, (title or "").lower()
