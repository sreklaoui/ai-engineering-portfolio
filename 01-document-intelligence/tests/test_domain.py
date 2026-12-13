from contract_extraction.domain.grounding import Grounder
from contract_extraction.domain.model import ExtractedField, GoldField, Outcome, Span
from contract_extraction.domain.scoring import Counts, judge_field, percentile

TEXT = (
    "This Agreement shall be governed by the laws of the State of New York.\n"
    "Neither party may assign this Agreement without the prior written   consent of the other."
)
GOV = Span(0, TEXT.index("\n"))
ASSIGN = Span(TEXT.index("Neither"), len(TEXT))


def test_grounder_tolerates_whitespace_case_and_curly_quotes():
    g = Grounder(TEXT)
    span = g.locate("neither party may assign this agreement without the prior written consent")
    assert span is not None and span.start == ASSIGN.start
    assert g.locate("“Governed by the laws”") is None  # quote marks are not in the text
    assert g.locate("governed by the laws of the State of New York") is not None


def test_grounder_rejects_paraphrase():
    assert Grounder(TEXT).locate("This contract is governed by New York law") is None


def _judge(present, quotes, gold_spans):
    pred = ExtractedField("f", present, tuple(quotes))
    return judge_field(pred, GoldField("f", tuple(gold_spans)), Grounder(TEXT)).outcome


def test_outcomes():
    q = "governed by the laws of the State of New York"
    assert _judge(True, [q], [GOV]) is Outcome.TP
    assert _judge(True, [q], [ASSIGN]) is Outcome.FP_FN  # right field claimed, wrong clause
    assert _judge(True, [q], []) is Outcome.FP
    assert _judge(False, [], [GOV]) is Outcome.FN
    assert _judge(False, [], []) is Outcome.TN
    assert _judge(True, ["New York law applies"], [GOV]) is Outcome.FP_FN  # ungrounded quote


def test_quote_must_be_mostly_inside_gold():
    # Quoting the whole contract to be safe is not a hit: under half of it is the gold clause.
    assert _judge(True, [TEXT], [Span(0, 20)]) is Outcome.FP_FN


def test_counts_and_percentile():
    c = Counts()
    for o in [Outcome.TP, Outcome.TP, Outcome.FP, Outcome.FN, Outcome.FP_FN, Outcome.TN]:
        c = c.add(o)
    assert (c.tp, c.fp, c.fn, c.tn) == (2, 2, 2, 1)
    assert c.precision == 0.5 and c.recall == 0.5 and c.f1 == 0.5
    assert Counts().precision is None
    assert percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 95) == 10
    assert percentile([3.0], 50) == 3.0
