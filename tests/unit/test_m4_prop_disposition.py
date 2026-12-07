"""Property 6: the disposition table is total and dominated by the contract.

Validates: Requirements 6.1, 6.2, 6.3, 6.4, 6.6. Expected values come from the
frozen rule (MASTER_SPEC "Disposition"), not from the implementation.
"""

from __future__ import annotations

from hypothesis import given, settings, strategies as st

from opsmem.contracts.evaluate import ContractVerdict
from opsmem.detector.types import Status
from opsmem.gateway.disposition import Disposition, decide

verdicts = st.sampled_from(list(ContractVerdict))
summaries = st.sampled_from(list(Status))
counts = st.integers(min_value=0, max_value=50)


@settings(max_examples=200)
@given(verdicts, summaries, counts)
def test_total_and_contract_dominates(verdict, summary, n):
    disp, reason = decide(verdict, summary, n)
    assert isinstance(disp, Disposition) and reason
    if verdict is ContractVerdict.INVALID:
        assert disp is Disposition.REJECT
    elif verdict is ContractVerdict.UNKNOWN:
        assert disp is Disposition.REVIEW
    elif summary is Status.FAMILIAR and n >= 1:
        assert disp is Disposition.ELIGIBLE
    else:
        assert disp is Disposition.ADVISORY_REVIEW


@settings(max_examples=200)
@given(summaries, counts)
def test_familiarity_never_overrides_contract(summary, n):
    assert decide(ContractVerdict.INVALID, summary, n)[0] is Disposition.REJECT
    assert decide(ContractVerdict.UNKNOWN, summary, n)[0] is Disposition.REVIEW


@settings(max_examples=200)
@given(verdicts, summaries, counts)
def test_eligible_only_for_valid_and_familiar(verdict, summary, n):
    disp, _ = decide(verdict, summary, n)
    if disp is Disposition.ELIGIBLE:
        assert verdict is ContractVerdict.VALID
        assert summary is Status.FAMILIAR and n >= 1


def test_enum_has_exactly_four_members_and_no_grant_words():
    assert {d.name for d in Disposition} == {"REJECT", "REVIEW", "ELIGIBLE", "ADVISORY_REVIEW"}
    assert len(Disposition) == 4
    for d in Disposition:
        text = (d.name + " " + d.value).lower()
        for banned in ("approve", "authorize", "allow", "safe"):
            assert banned not in text.replace("authorization", "")
