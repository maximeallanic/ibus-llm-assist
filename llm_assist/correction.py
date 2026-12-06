"""What a correction may change, and what is kept to undo it."""
import math
import unicodedata
from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache

from .boundaries import graphemes, is_word, tokens

# Share of the original's graphemes a correction may change; above it the model rephrased. Counted in graphemes so
# that one accented letter, one kana or one Arabic letter weighs the same. A grapheme is the smallest change there is,
# in every script: it is always allowed, and rounding up gives a short sentence the same latitude whatever its script
# (one grapheme of 高心。, three of Jai fain). A sentence of three graphemes with two faults stays refused.
# Calibrated with dev/bench (docs/benchmarks.md).
MAX_EDIT_RATIO = 0.3


def _nfc(parts: list[str]) -> list[str]:
    """Canonically equivalent texts compare equal: é as one code point or as e and a combining accent."""
    return [unicodedata.normalize('NFC', p) for p in parts]


def in_form_of(original: str, answer: str) -> str:
    """answer in the normalisation form original is written in, so that retyping it leaves the text the person wrote
    in the form they wrote it (a field may hold decomposed text, the model answers composed)."""
    for form in ('NFC', 'NFD'):
        if unicodedata.is_normalized(form, original):
            return unicodedata.normalize(form, answer)
    return answer


def _distance(a: list[str], b: list[str]) -> int:
    """Levenshtein distance between two grapheme sequences."""
    previous = list(range(len(b) + 1))
    for i, ga in enumerate(a, 1):
        current = [i]
        for j, gb in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ga != gb)))
        previous = current
    return previous[-1]


def _numbers(text: str) -> list[float]:
    return [value for value in (unicodedata.numeric(c, None) for c in unicodedata.normalize('NFC', text))
            if value is not None]


def _keeps_structure(original: str, corrected: str) -> bool:
    """Whether corrected only fixes words and adds punctuation: no word added or dropped, no symbol, list marker,
    mention sign, emoji or line break removed, replaced or added (a correction that drops them destroys what the
    person wrote). Where a script writes no spaces, a word is a whole run (see tokens), so only its marks are
    checked there."""
    a, b = _nfc(tokens(original)), _nfc(tokens(corrected))
    # A number is data, not wording: the numeric values the sentence holds, in order, come out exactly as they went
    # in, whatever the letters around them do (2eme -> 2ème) and in any script (三 -> 二, ² -> ³, ١٥٠٠).
    if _numbers(original) != _numbers(corrected):
        return False
    for op, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == 'equal':
            continue
        old, new = a[i1:i2], b[j1:j2]
        if sum(map(is_word, old)) != sum(map(is_word, new)):
            return False
        old_marks = Counter(t for t in old if not is_word(t))
        added = Counter(t for t in new if not is_word(t))
        added.subtract(old_marks)
        if any(n < 0 for n in added.values()):
            return False
        if any(n and unicodedata.category(mark)[0] != 'P' for mark, n in added.items()):
            return False
    return True


@lru_cache(maxsize=32)   # the client asks before applying, the controller again
def is_light_edit(original: str, corrected: str) -> bool:
    a, b = _nfc(graphemes(original)), _nfc(graphemes(corrected))
    if not a:
        return False
    return _distance(a, b) <= max(1, math.ceil(MAX_EDIT_RATIO * len(a))) and _keeps_structure(original, corrected)


def forget_sentences() -> None:
    """Drop what is remembered of the sentences typed: the text of a field is not kept when it loses the focus."""
    is_light_edit.cache_clear()


@dataclass
class LastCorrection:
    """A correction just applied: corrected replaced original right before the cursor.

    original and corrected both end with the text typed after the sentence while the model read it; sentence is the
    sentence alone, as it was sent for correction.
    """
    sentence: str
    original: str
    corrected: str
