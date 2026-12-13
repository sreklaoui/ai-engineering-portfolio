"""The dumb baseline: keyword rules, no model.

It exists so every LLM number has something to beat. Each field is a short list of regexes;
the first matching sentence becomes the quote. Quotes are always verbatim slices of the text,
so the baseline can be wrong but can never hallucinate a citation.
"""

from __future__ import annotations

import re
import time

from ...domain.model import Contract, ExtractedField, Extraction, ExtractionUsage, FieldSpec

_MONTH = (
    r"(?:january|february|march|april|may|june|july|august|september|october|november|december)"
)
_DATE = rf"(?:{_MONTH}\s+\d{{1,2}},?\s+\d{{4}}|\d{{1,2}}(?:st|nd|rd|th)?\s+(?:day\s+of\s+)?{_MONTH},?\s+\d{{4}})"

# (pattern, search only the opening N chars or None for whole text). Entity fields are labelled
# as short values in CUAD, so their patterns capture the value in group 1 and the baseline quotes
# only that; clause fields quote the whole sentence the keyword sits in.
RULES: dict[str, tuple[tuple[str, int | None], ...]] = {
    "parties": (
        (r"between\s*:?\s*([A-Z][\w.,&' -]{2,80}?)\s*(?:\(|,\s*a\s)", 4000),
        (r"between\s*:?\s*([A-Z][\w.,&' -]{2,80}?)\s+and\s", 4000),
    ),
    "agreement_date": ((rf"(?:dated|made|entered into)[^.]{{0,80}}?({_DATE})", 4000), (rf"({_DATE})", 3000)),
    "effective_date": ((rf"effective (?:date|as of)[^.]{{0,80}}?({_DATE})", None),),
    "expiration_date": (
        (r"initial term", None),
        (r"(?:remain|continue) in (?:full )?(?:force|effect)", None),
    ),
    "governing_law": ((r"governed by|construed in accordance with|laws of the state of", None),),
    "renewal_term": ((r"automatically renew|renewal term|successive (?:one|two|\d)", None),),
    "anti_assignment": ((r"assign[^.]{0,200}(?:consent|approval)|(?:consent|approval)[^.]{0,200}assign", None),),
    "cap_on_liability": (
        (r"(?:aggregate|total|maximum) liability|in no event shall[^.]{0,120}liab|shall not exceed", None),
    ),
    "exclusivity": ((r"(?<!non-)(?<!non )\bexclusive(?:ly)?\b", None),),
    "termination_for_convenience": (
        (r"terminat\w*[^.]{0,120}(?:for any reason|without cause|for convenience|at any time)", None),
    ),
}

_SENTENCE = re.compile(r"[^.;\n]+(?:[.;]|\n|$)")


def _sentence_around(text: str, start: int) -> str:
    """Return the sentence containing ``start``, as a verbatim slice of ``text``."""
    for m in _SENTENCE.finditer(text):
        if m.start() <= start < m.end():
            return m.group(0).strip()
    return text[start : start + 200].strip()


class KeywordBaselineExtractor:
    name = "keyword-baseline"
    model = None

    async def extract(self, contract: Contract, fields: tuple[FieldSpec, ...]) -> Extraction:
        started = time.perf_counter()
        out: dict[str, ExtractedField] = {}
        for spec in fields:
            quote = None
            for pattern, window in RULES.get(spec.key, ()):
                haystack = contract.text if window is None else contract.text[:window]
                m = re.search(pattern, haystack, flags=re.IGNORECASE | re.DOTALL)
                if m:
                    quote = m.group(1).strip() if m.groups() else _sentence_around(contract.text, m.start())
                    break
            out[spec.key] = ExtractedField(
                field=spec.key,
                present=quote is not None,
                quotes=(quote,) if quote else (),
            )
        return Extraction(
            contract_id=contract.id,
            fields=out,
            usage=ExtractionUsage(latency_s=time.perf_counter() - started, cost_usd=0.0),
        )
