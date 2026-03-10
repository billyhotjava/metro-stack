# metro-pr-05: runtime 路径去 worklog 化

日期: 2026-03-09
状态: DONE
归属 Sprint: `metro-pr-sprint-2`
Owner(角色): `Pack Backend`
优先级: P0
预计工期: 1.5d
前置依赖: `metro-pr-04`

## 目标

清理脚本和算法里对旧仓路径的隐式依赖，让运行产物回到 `runtime/artifacts/`。

## 背景

如果 Metro 运行时继续默认写 `worklog/.../raw`，那它名义上是 Pack，实质上仍依赖旧平台分叉时代的目录模型。

## 输入前提

- 新 Pack 根目录和 runtime 目录已存在
- backend 脚本已迁入新结构

## 范围

- `backend/scripts/run-*.sh`
- `backend/src/metro_mlops/*`
- `runtime/metro/*`

## 非目标

- 不在本任务中做宿主安装联调
- 不在本任务中做统一 artifact schema 设计

## 实施拆解

- [x] 为脚本补充 `METRO_PACK_ROOT`、`METRO_ARTIFACT_ROOT` 等环境变量模型
- [x] 清理算法默认输出目录中的旧仓硬编码
- [x] 校正 runtime 辅助脚本与 scheduler 示例路径

## 交付物

- 基于 `METRO_PACK_ROOT` / `METRO_ARTIFACT_ROOT` 的脚本路径模型
- `runtime/artifacts/`, `runtime/logs/`, `runtime/runs/`

## 风险

- 辅助脚本众多，若漏改某条冷门脚本，会在后续运行期暴露隐式耦合

## 验收清单

- [x] 新脚本默认不写 `worklog/.../raw`
- [x] 新算法默认不依赖 `/opt/prod/dts-aistack`
- [x] runtime 目录已具备产物、日志、run 状态容器
