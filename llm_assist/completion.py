"""The suggestion shown after the cursor. It shrinks while the user types along it and vanishes otherwise."""
import unicodedata

from .boundaries import graphemes, is_line_break

# Invisible format characters (category Cf) a suggestion may carry: the joiners ZWNJ and ZWJ, which Persian and the
# Indic scripts need, and the implicit direction marks LRM, RLM and ALM, which right-to-left writing uses and which
# cannot reorder the text around them. Every other one (overrides, embeddings, isolates, zero-width space, word
# joiner, byte order mark, soft hyphen, tags) is invisible and has no place in a suggestion.
_ALLOWED_FORMAT = frozenset({0x200c, 0x200d, 0x200e, 0x200f, 0x061c})


def _forbidden(char: str) -> bool:
    category = unicodedata.category(char)
    return category in ('Cc', 'Zl', 'Zp') or category == 'Cf' and ord(char) not in _ALLOWED_FORMAT


def clean_completion(text: str | None) -> str | None:
    """text cut at its first line break, or None when nothing sound is left to offer.

    A suggestion continues the sentence being typed: one that opens with a line break asks for a new paragraph, and
    a control or invisible format character would land in the person's text unseen. Better no suggestion than a damaged one.
    """
    if not text:
        return None
    for i, char in enumerate(text):
        if is_line_break(char):
            text = text[:i]
            break
    if not text.strip():
        return None
    if any(_forbidden(c) for c in text):
        return None
    return text




class Suggestion:
    def __init__(self) -> None:
        self.text = ''

    def show(self, text: str) -> None:
        self.text = text

    def consume(self, char: str) -> bool:
        """The user typed char: drop it from the front if the suggestion starts with it, else clear."""
        parts = graphemes(self.text)
        if parts and unicodedata.normalize('NFC', parts[0]) == unicodedata.normalize('NFC', char):
            self.text = ''.join(parts[1:])
            return True
        self.text = ''
        return False

    def take(self) -> str:
        text, self.text = self.text, ''
        return text

    def clear(self) -> None:
        self.text = ''
