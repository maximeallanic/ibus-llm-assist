"""How much text is looked at and sent: bounds on the work done per keystroke and on the size of a request."""

# The server unit this project installs runs llama-server with --ctx-size 8192: a request past the context is refused
# (HTTP 400). A server of your own with a smaller context needs a smaller bound than this one. The server
# counts tokens, and no script has a token shorter than one byte of UTF-8, so the byte length of the text is an upper
# bound of its token count in every script, with no tokenizer and no language assumed. Half the context is left to
# the instructions, the chat template and the answer.
MAX_PROMPT_BYTES = 4096

# Characters before the cursor the segmentation looks at: the work done on each keystroke does not grow with the
# document. A sentence that does not start inside this window is too long to be sent anyway.
WINDOW_CHARS = 4096


def fits(text: str) -> bool:
    """Whether text may be sent to the model."""
    # A code point takes at most four bytes: only a text that may be near the limit is encoded.
    return len(text) <= MAX_PROMPT_BYTES and len(text.encode()) <= MAX_PROMPT_BYTES
