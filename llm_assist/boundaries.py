"""Unicode text boundaries (graphemes, sentences) computed by Pango, so that no rule depends on one language.

PyGObject misreads PangoLogAttr (a struct of bit fields), so pango_get_log_attrs is called through ctypes and the
bits are read by mask. Offsets are Python code-point offsets, the unit IBus uses for surrounding text.
"""
import ctypes
import unicodedata

_pango = ctypes.CDLL('libpango-1.0.so.0')
_pango.pango_language_get_default.restype = ctypes.c_void_p
_pango.pango_get_log_attrs.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_void_p,
                                       ctypes.c_void_p, ctypes.c_int]
_pango.pango_get_log_attrs.restype = None

# Bit positions in PangoLogAttr (pango-break.h, declaration order of the guint fields).
_CURSOR_POSITION = 1 << 4
_WORD_END = 1 << 6
_SENTENCE_BOUNDARY = 1 << 7
_WORD_BOUNDARY = 1 << 12

# Stand-in for text not typed yet. The end of a text is always a sentence boundary for Pango; appending a
# character that neither continues a sentence nor starts with a lowercase letter (UAX #29 rules SB8 and SB8a)
# keeps only the boundaries the text itself carries. U+FFFC (object replacement) has no sentence property.
_NEXT = '\ufffc'


def _attrs(text: str) -> list[int]:
    """One flag word per position, len(text) + 1 entries."""
    data = text.encode('utf-8')
    n = len(text) + 1
    buf = (ctypes.c_uint32 * n)()
    _pango.pango_get_log_attrs(data, len(data), -1, _pango.pango_language_get_default(), buf, n)
    return list(buf)


def graphemes(text: str) -> list[str]:
    """User-perceived characters of text."""
    if not text:
        return []
    attrs = _attrs(text)
    cuts = [i for i in range(1, len(text)) if attrs[i] & _CURSOR_POSITION] + [len(text)]
    out, start = [], 0
    for cut in cuts:
        out.append(text[start:cut])
        start = cut
    return out


# Characters that join letters into one word (UAX #29 MidLetter and the apostrophes of MidNumLet): "J'ai", "l·l".
# The full stop, also MidNumLet, is left out so that "site.Pour" stays two words.
_JOINERS = frozenset('\'\u2019\u02bc\uff07\u00b7\u0387\u05f4\u2027\ufe13\ufe55')


def is_line_break(char: str) -> bool:
    """Whether char ends a line: the line boundaries of str.splitlines (LF, CR, NEL, U+2028, U+2029 and others)."""
    return len((char + '.').splitlines()) > 1


def _is_word_part(grapheme: str) -> bool:
    return unicodedata.category(grapheme[0])[0] in 'LMN'


def tokens(text: str) -> list[str]:
    """The words and marks of text, spaces dropped and line breaks kept as marks.

    A word is a run of letters, marks and digits, joined by an apostrophe-like character: scripts written without
    spaces (Chinese, Japanese, Thai) make one word of a whole run. A mark is any other grapheme that is not a space:
    punctuation, symbol, emoji, line break.
    """
    out: list[str] = []
    parts = graphemes(text)
    word = ''
    for i, g in enumerate(parts):
        if _is_word_part(g):
            word += g
            continue
        if word and g in _JOINERS and i + 1 < len(parts) and _is_word_part(parts[i + 1]):
            word += g
            continue
        if word:
            out.append(word)
            word = ''
        if is_line_break(g) or not g.isspace():
            out.append(g)
    if word:
        out.append(word)
    return out


def is_word(token: str) -> bool:
    return _is_word_part(token)


# Scripts that write no full stop and separate sentences with a space (Thai, Lao, Khmer): UAX #29 finds no sentence
# end in them, so a space after a letter of these scripts is taken as the end of the sentence or clause before it.
_SPACE_SEPARATED = ('THAI', 'LAO', 'KHMER')


def _space_ends_sentence(text: str, i: int) -> bool:
    """Whether the run of spaces that ends at offset i closes a sentence of a script without full stop."""
    if not text[i - 1].isspace() or (i < len(text) and text[i].isspace()):
        return False
    j = i - 1
    while j > 0 and text[j - 1].isspace():
        j -= 1
    return j > 0 and unicodedata.name(text[j - 1], '').startswith(_SPACE_SEPARATED) and not is_line_break(text[i - 1])


# Sentence ends UAX #29 does not know: the Greek question mark, which is written as the semicolon (U+037E is the same
# mark and normalises to it) and ends the sentence only after a Greek letter, and the Tibetan shad.
_GREEK_QUESTION_MARKS = ';\u037e'
_TIBETAN_SHAD = '\u0f0d'


def _terminator_ends_sentence(text: str, i: int) -> bool:
    """Whether the spaces that end at offset i follow a sentence end that UAX #29 does not carry (see above)."""
    if i < len(text) and text[i].isspace():
        return False
    j = i
    while j > 0 and text[j - 1].isspace():
        j -= 1
    if j == 0 or j == i and i < len(text):   # the mark is followed by a space or ends the text
        return False
    mark = text[j - 1]
    if mark == _TIBETAN_SHAD:
        return True
    if mark not in _GREEK_QUESTION_MARKS:
        return False
    greek_before = j > 1 and unicodedata.name(text[j - 2], '').startswith('GREEK') and text[j - 2].isalpha()
    return greek_before or mark == '\u037e'


def _sentence_boundaries(text: str) -> list[int]:
    """Offsets inside or at the end of text where a sentence ends, ignoring the boundary at the end of text."""
    attrs = _attrs(text + _NEXT)
    return [i for i in range(1, len(text) + 1)
            if attrs[i] & _SENTENCE_BOUNDARY or _space_ends_sentence(text, i) or _terminator_ends_sentence(text, i)]


def ends_sentence(text: str, offset: int) -> bool:
    """Whether a finished sentence ends at offset (trailing spaces belong to the sentence they follow)."""
    return offset in _sentence_boundaries(text[:offset])


def sentence_start_before(text: str, offset: int) -> int:
    """Start of the sentence that ends at offset."""
    starts = [b for b in _sentence_boundaries(text[:offset]) if b < offset]
    return starts[-1] if starts else 0


def cut_at_sentence_end(text: str) -> str:
    """text up to its first sentence end, trailing spaces dropped; the whole text if no sentence ends in it."""
    ends = [b for b in _sentence_boundaries(text) if text[:b].strip()]
    return text[:ends[0]].rstrip() if ends else text


def trim_to_word_end(text: str) -> str:
    """text without its last word, which may be cut short; the whole text if it holds a single word."""
    attrs = _attrs(text)
    ends = [i for i in range(1, len(text)) if attrs[i] & _WORD_END]
    return text[:ends[-1]] if ends else text


def at_word_boundary(text: str, offset: int) -> bool:
    """Whether offset falls between two words (UAX #29) rather than inside one; the end of text always does.

    Scripts written without spaces get the boundaries Pango finds in them: between ideographs for Chinese and
    Japanese, none inside a run of Thai or Lao, which Pango splits only with a dictionary it does not have.
    """
    if offset >= len(text):
        return True
    return bool(_attrs(text)[offset] & _WORD_BOUNDARY)
