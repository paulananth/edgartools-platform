# Every script runs anywhere

Type: task
Status: open
Owner: claude

## Question

Operator, 2026-12-22: "dont have anything with aws only every script should run anywhare", and on how: "Make them work anywhere" (keep what each
script does; the place is given, not written in). Anywhere means: any machine with Docker, and any cloud or none. It covers one machine's ties too
(this Mac's launch agent and sleep tools).

## The pattern

A place is an address the caller gives, and its form picks the code, as three scripts already do: `CAPTURES` is a folder or `s3://`, `LOAD_LIMITS`
a file or `ssm:`, `monitoring.py target` a `host:port`. No cloud-provider layer is added. No account number, region or resource name is written in a
script. The Step Functions emulator stays: it is a container.

## Parts

- [x] Inventory (2026-12-22 21:52 ET): lines naming AWS or one machine's tools, outside tests, docs and Terraform, counted by script
  - Load monitoring and watching: `monitor_when_loading.sh`, `aws-monitor.sh`, `install_keeper.sh` (Mac only), `monitor_on_load_start.sh`,
    `aws_watch.py`, `monitoring.py`
  - Load running and scaling: `load.sh`, `compose.yml`, `clean.sh`, `load_scale.py`, `load_limits.py`, `load_jobs.py`, `activity_worker.py`,
    `capture_folders.py`, `keep_logs.py`, `bezalel/bookkeeping/clean/artifacts.py`, `rules/load-jobs.yaml`
  - Images and files: `aws-image.sh`, `aws-deploy.sh`, `image-status.sh`, `publish_image.py`, `aws-publish.sh`, `aws-catalog.sh`,
    `loader-image.yml`
  - Account administration: `infra/scripts/*`, `scripts/ops/*`, `access-audit`, `dispatch_alerts.py`, `aws-dev-application.json`, Terraform
- [ ] Monitor and watch a load from its exporter's address alone: run and state read from the exporter; finding a cloud task's address is one
  optional step that yields an address; no launch agent is needed to keep the monitor up; `up` points Prometheus at the address it is given
- [ ] Scale a load on any machine: `load_scale.py` reads the load's status and writes through `LOAD_LIMITS`
- [ ] Images: the registry and commit are given; a machine with Docker needs no deploy step
- [ ] Files: publishing captures, the catalog status and kept logs take a source and a destination, a folder or a bucket
- [ ] Running a load: `load.sh` and the worker assume no tool of one machine
- [ ] Account administration and Terraform stay specific to their cloud, as told to the operator with the question; account values written in
  scripts are given instead, and a script nothing calls is reported
- [ ] Learning → skill
