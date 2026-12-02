# iapd.adv and iapd.adv.fund: the monthly capture

The retained files are the provider's monthly Form ADV filing data (a zip of 101 CSV tables, one per form item). The two sources read the same files: iapd.adv (advisers, custody, custodians) and iapd.adv.fund (private funds). One capture file, `sources/iapd.adv/capture.yaml`, serves both.

## Listing

The provider publishes a JSON listing of its monthly files (its address is in the capture file, which approves it alone). Finding the files is automatic: `sec_daily_capture.py --source iapd.adv` reads the listing, takes each file with no complete `monthly-<yyyymm>` folder after the first held one (a gap is filled), and writes one folder each. Nothing runs it on a schedule yet: a schedule is an open decision (a zero-cost one on this Mac, or a task on AWS, which adds a paid service and needs the operator's word). The first run names its start with `--since`; later runs take the files after the newest folder. The retained March and June 2026 folders keep their names; `--since 2026-07-01` skips them.

## Real month

The listing names 5 files from July to November 2026. July captured with 2 requests (the listing and the zip). One disposable-store load of July: `adv_custody` holds 3,175 rows, equal to an independent count of the 5K(3) table in the zip; the replay loaded 0; the mastering target loaded the zip once and a replay loaded 0.

## Decisions

- **iapd.adv:** MDM, RDM and silver unchanged.
- **iapd.adv.fund:** the private funds and their advisers are mastered (fund structures and links). The fund's other Schedule D facts (assets, investor counts) must also be stored: a source is completely mastered and stored, and only the operator's recorded word leaves data out. Their silver tables are an open part of ticket 18.
