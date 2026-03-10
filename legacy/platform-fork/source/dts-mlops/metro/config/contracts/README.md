# contracts

用于存放地铁场景的数据契约规范文件（版本化管理）。

- `metro_xls_contract_v2.schema.json`：`P0-01` 工业数据契约 v2（6 个 `.xls` 样例统一口径）

说明：

- 校验脚本入口：`source/dts-mlops/metro/src/metro_mlops/contracts/validate_xls_contract.py`
- 一键执行脚本：`source/dts-mlops/metro/scripts/run-p0-01-baseline.sh`
- 运行时证据输出：`worklog/v3.0.1/MLops/metro/raw/contract-*.json`
