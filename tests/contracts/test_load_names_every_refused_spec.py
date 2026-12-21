"""A load names every silver table whose held spec differs, before it submits anything; invented tables only."""
import json
from pathlib import Path

import pytest

from bezalel.rules.loading import Loader, RunStopped


def loader(held: dict):
    """A loader whose store answers, for each table, whether it is created and whether its spec is the same."""
    loading = object.__new__(Loader)
    loading.asked = []

    def commands(duty, store, command, *specs):
        loading.asked.append(specs)
        return json.dumps([{"table": Path(spec).stem, **held[Path(spec).stem]} for spec in specs])

    loading.commands = commands
    return loading


def test_every_table_that_differs_is_named_in_one_stop():
    held = {"alpha": {"created": True, "same": True}, "beta": {"created": True, "same": False},
            "gamma": {"created": False, "same": False}, "delta": {"created": True, "same": False}}

    with pytest.raises(RunStopped) as stopped:
        loader(held).created([Path(f"{name}.yaml") for name in held])

    message = str(stopped.value)
    assert "silver.beta holds another spec than beta.yaml" in message
    assert "silver.gamma is not in the store for gamma.yaml" in message
    assert "silver.delta holds another spec than delta.yaml" in message
    assert "silver.alpha" not in message


def test_tables_that_all_match_pass():
    held = {"alpha": {"created": True, "same": True}, "beta": {"created": True, "same": True}}

    assert loader(held).created([Path("alpha.yaml"), Path("beta.yaml")]) == ["alpha.yaml", "beta.yaml"]


def test_the_store_is_asked_once_for_every_table_a_load_writes():
    held = {name: {"created": True, "same": True} for name in ("alpha", "beta", "gamma")}
    asking = loader(held)
    asking.created([Path(f"{name}.yaml") for name in held])
    assert len(asking.asked) == 1 and len(asking.asked[0]) == 3


def test_a_load_that_writes_master_data_alone_asks_for_no_table():
    asking = loader({})  # `silver created` refuses to be asked about no table

    assert asking.created([]) == []
    assert asking.asked == []
