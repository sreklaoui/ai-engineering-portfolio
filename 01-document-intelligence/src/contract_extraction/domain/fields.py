"""The ten CUAD fields this project extracts.

Definitions are the ones CUAD gives its annotators, lightly trimmed. The mix is deliberate:
four short entity-like fields and six clauses, with frequencies in the full dataset from
~36% (Exclusivity) to ~100% (Parties), so the eval sees both easy and hard cases.
"""

from __future__ import annotations

from .model import FieldSpec

FIELDS: tuple[FieldSpec, ...] = (
    FieldSpec(
        key="parties",
        label="Parties",
        definition="The two or more parties who signed the contract.",
        kind="entity",
    ),
    FieldSpec(
        key="agreement_date",
        label="Agreement Date",
        definition="The date of the contract.",
        kind="entity",
    ),
    FieldSpec(
        key="effective_date",
        label="Effective Date",
        definition="The date when the contract is effective.",
        kind="entity",
    ),
    FieldSpec(
        key="expiration_date",
        label="Expiration Date",
        definition="On what date will the contract's initial term expire?",
        kind="entity",
    ),
    FieldSpec(
        key="governing_law",
        label="Governing Law",
        definition="Which state/country's law governs the interpretation of the contract?",
        kind="clause",
    ),
    FieldSpec(
        key="renewal_term",
        label="Renewal Term",
        definition=(
            "What is the renewal term after the initial term expires? This includes automatic "
            "extensions and unilateral extensions with prior notice."
        ),
        kind="clause",
    ),
    FieldSpec(
        key="anti_assignment",
        label="Anti-Assignment",
        definition=(
            "Is consent or notice required of a party if the contract is assigned to a third party?"
        ),
        kind="clause",
    ),
    FieldSpec(
        key="cap_on_liability",
        label="Cap On Liability",
        definition=(
            "Does the contract include a cap on liability upon the breach of a party's obligation? "
            "This includes time limitation for the counterparty to bring claims or maximum amount "
            "for recovery."
        ),
        kind="clause",
    ),
    FieldSpec(
        key="exclusivity",
        label="Exclusivity",
        definition=(
            "Is there an exclusive dealing commitment with the counterparty? This includes a "
            "commitment to procure all requirements from one party of certain technology, goods, "
            "or services or a prohibition on licensing or selling technology, goods or services "
            "to third parties, or a prohibition on collaborating or working with other parties."
        ),
        kind="clause",
    ),
    FieldSpec(
        key="termination_for_convenience",
        label="Termination For Convenience",
        definition=(
            "Can a party terminate this contract without cause (solely by giving a notice and "
            "allowing a waiting period to expire)?"
        ),
        kind="clause",
    ),
)

FIELD_KEYS: tuple[str, ...] = tuple(f.key for f in FIELDS)
FIELDS_BY_KEY: dict[str, FieldSpec] = {f.key: f for f in FIELDS}
FIELDS_BY_CUAD_LABEL: dict[str, FieldSpec] = {f.label: f for f in FIELDS}
