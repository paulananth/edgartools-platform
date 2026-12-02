# iapd.adv and iapd.adv.fund: the monthly capture

The retained files are the provider's monthly Form ADV filing data (a zip of 101 CSV tables, one per form item). The two sources read the same files: iapd.adv (advisers, custody, custodians) and iapd.adv.fund (private funds). One capture file, `sources/iapd.adv/capture.yaml`, serves both.

## Listing

The provider publishes a JSON listing of its monthly files (the platform's earlier acquisition read it; its address is in the capture file and is approved by that file alone). The capture is automatic: `sec_daily_capture.py --source iapd.adv` reads the listing, takes each file with no complete `monthly-<yyyymm>` folder, and writes one folder each. The first run names its start with `--since`; later runs take the files after the newest folder. The retained March and June 2026 folders keep their names; `--since 2026-07-01` skips them.

## Real month

The listing names 5 files from July to November 2026. July captured with 2 requests (the listing and the zip). One disposable-store load of July: `adv_custody` holds 3,175 rows, equal to an independent count of the 5K(3) table in the zip; the replay loaded 0; the mastering target loaded the zip once and a replay loaded 0.

## Decisions

- **iapd.adv:** MDM, RDM and silver unchanged.
- **iapd.adv.fund:** the private funds and their advisers are mastered (fund structures and links). No silver table for the fund's other Schedule D facts (assets, investor counts): no reader or question needs them, so building one is over-production; revisit when a question names them.
