"""The `mdm` commands are each bound to one
function (platform validation slice 2a)."""
from __future__ import annotations

import pytest

from edgar_warehouse.cli import build_parser
from edgar_warehouse.mdm import commands as commands

@pytest.mark.parametrize("argv,function", [
    (["mdm", "check-connectivity"], "check_connectivity"),
    (["mdm", "steward", "split", "--merge", "m", "--by", "Sam", "--reason", "wrong", "--policy-digest", "d"], "steward_split"),
])
def test_each_command_runs_its_function(monkeypatch, argv, function):
    called = []
    monkeypatch.setattr(commands, function, lambda args: called.append(args.mdm_command) or 0)
    args = build_parser().parse_args(argv)
    assert args.handler(args) == 0 and called == [argv[1]]


def test_a_split_previews_unless_confirmed_and_needs_who_and_why():
    parser = build_parser()
    split = ["mdm", "steward", "split", "--merge", "m", "--by", "Sam", "--reason", "two different companies",
             "--policy-digest", "d"]
    assert parser.parse_args(split).confirm is False and parser.parse_args([*split, "--confirm"]).confirm is True
    for missing in ("--by", "--reason", "--merge", "--policy-digest"):
        argv = split[:]
        at = argv.index(missing)
        del argv[at:at + 2]
        with pytest.raises(SystemExit):
            parser.parse_args(argv)


def test_init_takes_only_the_runtime_role():
    args = build_parser().parse_args(["mdm", "init", "--application-role", "invented"])
    assert args.application_role == "invented"
    assert not hasattr(args, "prepared_store") and not hasattr(args, "application_host")
