# Contract Validation Snapshot (2026-02-20 15:51:18)

- Source: `worklog/v3.0.0/MLops/metro/raw/contract-validation-20260220T155118.json`
- Result: `ok=true`
- Files: `6`
- Errors: `0`
- Warnings: `0`

## Key Checks

- All files contain required sheets: `general`, `traffic_source`.
- All `general` sheets have `TIME_POINT` as first column header.
- All files contain valid ISO timestamps in both sheets.
- All `traffic_source` sheets match expected column count `256`.
