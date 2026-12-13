"""Find where a quoted passage sits in the contract, tolerating formatting noise.

An extractor's quote counts as grounded only if it appears in the contract once whitespace,
quote styles, dashes and case are normalised. Anything else is a hallucinated quote. This is
the check that catches a model paraphrasing a clause and presenting it as a citation.
"""

from __future__ import annotations

from .model import Span

_TRANSLATE = str.maketrans(
    {
        "‘": "'",
        "’": "'",
        "“": '"',
        "”": '"',
        "–": "-",
        "—": "-",
        " ": " ",
    }
)

MIN_QUOTE_CHARS = 3


def _normalise_with_map(text: str) -> tuple[str, list[int]]:
    """Lowercase, unify punctuation, collapse whitespace; keep each char's original index."""
    out: list[str] = []
    index: list[int] = []
    previous_space = True
    for i, ch in enumerate(text.translate(_TRANSLATE)):
        if ch.isspace():
            if previous_space:
                continue
            out.append(" ")
            index.append(i)
            previous_space = True
        else:
            out.append(ch.lower())
            index.append(i)
            previous_space = False
    while out and out[-1] == " ":
        out.pop()
        index.pop()
    return "".join(out), index


def normalise(text: str) -> str:
    return _normalise_with_map(text)[0]


class Grounder:
    """Locates quotes in one contract. Build once per contract, reuse for every quote."""

    def __init__(self, text: str) -> None:
        self._norm, self._index = _normalise_with_map(text)

    def locate_all(self, quote: str) -> tuple[Span, ...]:
        """Every place the quote occurs. Short quotes (a party name, a date) repeat, and the
        lawyers may have marked only some occurrences, so scoring looks at all of them."""
        needle = normalise(quote).strip(" .;,")
        if len(needle) < MIN_QUOTE_CHARS:
            return ()
        spans = []
        pos = self._norm.find(needle)
        while pos >= 0:
            spans.append(Span(self._index[pos], self._index[pos + len(needle) - 1] + 1))
            pos = self._norm.find(needle, pos + 1)
        return tuple(spans)

    def locate(self, quote: str) -> Span | None:
        spans = self.locate_all(quote)
        return spans[0] if spans else None
