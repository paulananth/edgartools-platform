# The load monitor's exporter takes no reading

Status: open
Type: bug

In the forced load of 2026-11-30 the task logged `NameError` from `skills/load-monitoring/scripts/exporter.py` at 14:13
and 15:34 ET: it calls `time.time()` and `time.sleep()` and imports no `time`.

## Checklist
- [x] A failing test, then the import: `test_the_print_command_writes_one_reading_of_the_load` failed with
  `NameError: name 'time' is not defined` at the reading (2026-11-30 21:17 ET)
- [x] Deploy: image f18cb960 published to ECR and applied as `edgartools-prod-load:15`; the live containers read that
  tag and a second Terraform plan showed no changes; the logins secret is scheduled for deletion again (2026-11-30 21:54 ET)
- [ ] Seen on a deployed load: the exporter serves readings.
- [x] Learning → skill: none; the test runs the command, so a missing name fails CI (2026-11-30 21:17 ET)
