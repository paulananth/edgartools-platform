"""A feed names its provider; the provider's hosts and identity rule come from `sources/providers.yaml` (invented values)."""
from __future__ import annotations

import pytest

from edgar_warehouse.control_contract import Blocked
from edgar_warehouse.rules import files, shape
from edgar_warehouse.rules.acquisition_authority import acquisition
from edgar_warehouse.workers import provider_capture

FEED = {"family": "fixture", "datasets": ["fixture.v1"], "scope": ["fixture"], "provider": "invented",
        "capabilities": {"capture": "provider.capture", "fetch": "http.conditional"},
        "completeness": {"format": "json", "required": [], "allow_empty": True, "max_bytes": 1024},
        "required_producers": ["capture"], "url_prefixes": ["https://one.invalid/data/"]}
REGISTRY = "providers:\n  invented:\n    hosts: [one.invalid, two.invalid]\n    identity: email\n  other:\n    hosts: [three.invalid]\n"


def source(tmp_path, feed=FEED, registry=REGISTRY, targets=None):
    (tmp_path / "rules").mkdir(parents=True)
    folder = tmp_path / "sources" / "fixture"
    folder.mkdir(parents=True)
    (tmp_path / "sources" / "providers.yaml").write_text(registry)
    body = {"source": "fixture", "acquisition": {"version": 1, "feeds": {"fixture": feed}}}
    if targets:
        body["bookkeeping"] = {"version": 2, "targets": targets}
    (folder / "source.yaml").write_text(files.dumps(body))
    return folder / "source.yaml"


def test_a_feed_carries_its_providers_hosts_and_identity_rule(tmp_path):
    feed = files.load_source(source(tmp_path))["acquisition"]["feeds"]["fixture"]
    assert feed["provider"] == {"name": "invented", "hosts": ["one.invalid", "two.invalid"], "identity": "email"}


def test_a_feed_naming_a_provider_the_registry_lacks_is_refused(tmp_path):
    with pytest.raises(files.RulesFileError, match="no provider unknown"):
        files.load_source(source(tmp_path, {**FEED, "provider": "unknown"}))


def test_a_feed_that_writes_its_providers_hosts_itself_is_refused(tmp_path):
    with pytest.raises(files.RulesFileError, match="names its provider"):
        files.load_source(source(tmp_path, {**FEED, "provider": {"name": "other", "hosts": ["one.invalid"]}}))


def test_a_host_two_providers_list_is_refused(tmp_path):
    with pytest.raises(files.RulesFileError, match="one.invalid"):
        files.load_source(source(tmp_path, registry=REGISTRY + "  third:\n    hosts: [one.invalid]\n"))


def test_a_feed_whose_url_is_on_a_host_its_provider_does_not_list_is_refused(tmp_path):
    body = files.load_source(source(tmp_path, {**FEED, "url_prefixes": ["https://three.invalid/"]}))
    with pytest.raises(Blocked, match="three.invalid"):
        acquisition(body)
    assert acquisition(files.load_source(source(tmp_path / "b")))["fixture"]["provider"] == {
        "name": "invented", "hosts": ["one.invalid", "two.invalid"], "identity": "email"}


def test_writing_a_source_back_names_its_provider(tmp_path):
    body = files.load_source(source(tmp_path))
    files.write_source(body, tmp_path / "out")
    assert files.load(tmp_path / "out" / "source.yaml")["acquisition"]["feeds"]["fixture"]["provider"] == "invented"


def test_a_provider_capture_holds_its_providers_lease(tmp_path):
    body = files.load_source(source(tmp_path, targets={"capture": {"capture": "provider"}}))
    (step,) = body["bookkeeping"]["targets"]["capture"]["steps"]
    assert step["leases"] == ["provider:invented", "output:{destination}"]
    with pytest.raises(shape.ShapeError, match="provider"):
        shape.expand({"capture": "provider"})


def test_a_provider_that_asks_for_an_email_refuses_an_identity_without_one():
    provider = {"name": "invented", "hosts": ["one.invalid"], "identity": "email"}
    assert provider_capture.identity_for(provider, "Invented contact@example.invalid") == "Invented contact@example.invalid"
    with pytest.raises(ValueError, match="email"):
        provider_capture.identity_for(provider, "Invented")
    assert provider_capture.identity_for({"name": "other", "hosts": ["three.invalid"]}, "Invented") == "Invented"
