"""A catalog task says in plain words what its step does, except the steps the operator left as they are."""

import pytest

from bezalel.rules import catalog


@pytest.mark.parametrize("operation, name", [
    ("source.read", "Source extract"), ("source.combine", "Combine"), ("mdm.prepare", "Prepare"),
    ("mastering.merge", "Merge"), ("silver.land", "Land in Silver"), ("silver.derive", "Derive"),
])
def test_a_step_carries_its_plain_name_and_opens_with_what_it_does(operation, name):
    labels, sentence = catalog._task_words({"operation": operation})
    assert labels == {"displayName": name}
    assert sentence.startswith(name + ": ") and "defined in the rules file" in sentence


def test_the_change_journal_step_keeps_its_step_name():
    assert catalog._task_words({"operation": "journal.record"}) == ({}, "")
