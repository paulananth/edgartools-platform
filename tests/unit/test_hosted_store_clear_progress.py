from edgar_warehouse.hosted_store_clear_progress import record_backup_waiver, record_unit, snapshot, start_run


def test_backup_waiver_records_each_named_store_without_claiming_a_backup(tmp_path):
    run_id = start_run(stores_folder=tmp_path)
    result = record_backup_waiver(
        run_id, ["mdm", "silver", "rdm"], "Waive the MDM, Silver and RDM backups; rebuild from captures and pinned codes.", tmp_path,
    )
    step = result["steps"]["backups"]
    assert step["state"] == "complete"
    assert step["completed"] == 3
    assert step["waived"] == 3
    assert set(step["units"].values()) == {"waived"}


def test_mirror_steps_are_distinct_and_complete_only_from_their_verified_units(tmp_path):
    run_id = start_run(stores_folder=tmp_path)
    record_unit(run_id, "mirror_suspend", "suspended", "completed", tmp_path)
    record_unit(run_id, "mirror_restore", "reconciled", "completed", tmp_path)
    record_unit(run_id, "mirror_restore", "restarted", "completed", tmp_path)
    current = snapshot(run_id, tmp_path)
    assert current["steps"]["mirror_suspend"]["state"] == "complete"
    assert current["steps"]["mirror_restore"]["state"] == "running"
    record_unit(run_id, "mirror_restore", "readback", "completed", tmp_path)
    assert snapshot(run_id, tmp_path)["steps"]["mirror_restore"]["state"] == "complete"
