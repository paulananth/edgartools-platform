"""A record's id is computed from its stored text, so a change of words in the code never moves one."""
from bezalel.mdm.evidence import assertion, decision, deferred_record


def test_invented_records_keep_their_ids():
    first = assertion(source_code="invented.source.v1", record_key="R-1", publication_key="P-1", revision=1,
                      effective_at=None, kind="company", fields={"name": "Invented Co"})
    reread = assertion(source_code="invented.source.v1", record_key="R-2", publication_key="P-1", revision=2,
                       effective_at="2026-01-02T03:04:05+00:00", kind="security", fields={"name": "Invented Note"},
                       mapping_version=2)
    held = deferred_record(source_code="invented.source.v1", publication_key="P-1", record_locator="L-1", schema_version="1",
                           reason="classification_invented", raw_record={"a": "b"}, provenance={}, probable_kind="person")
    merged = decision("merge", actor="steward", reason="invented evidence", at="2026-01-02T03:04:05+00:00", kind="company")

    assert first["assertion_id"] == "939969be4df9615b476cb399d5ad1096321357a7b3ea4dfb3915fabd9d7f609c"
    assert reread["assertion_id"] == "807e2a11b821ab9df0cc1447b77a17ea0ffde647c413e9c0efe530982096b262"
    assert held["deferred_id"] == "8e8bc6f3f3e7f2f04c90fa2cda6d59457fc79bf0323bf18798556e8f62eaac3c"
    assert merged["decision_id"] == "d2a4eca820bbf1f910a28cf59e25627c86eaca6a3f3372a63ccb9db8e99be2d9"
