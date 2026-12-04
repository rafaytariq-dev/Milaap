"""Runs last in this folder: no response, log line or script output of the whole run so far
contains any private-fact answer used by the registry tests."""

from tests.conftest import SecretLeakRecorder
from tests.registry.helpers import SECRET_ANSWERS


def test_no_output_contains_a_fact_answer(leak_recorder: SecretLeakRecorder) -> None:
    assert SECRET_ANSWERS, "No answers were recorded; the scan would be meaningless."
    assert leak_recorder.texts
    leaks = [answer for answer in SECRET_ANSWERS for text in leak_recorder.texts if answer in text]
    assert leaks == []
