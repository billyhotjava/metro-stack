# Legacy Archive

这里保存 `metro-stack` 作为整套 `dts-stack v3.0.1` 行业分叉时的原始平台壳。

主要内容：

- `platform-fork/source/`
  原 `dts-admin / dts-platform / dts-analytics / dts-mlops` 等源码树。
- `platform-fork/services/`
  原容器运行时数据、初始化脚本和依赖服务目录。
- `platform-fork/builds/`
  原镜像构建目录。
- `platform-fork/deploy/`
  原部署清单。
- `platform-fork/root-files/`
  原顶层 `README`、`docker-compose`、`init.sh` 等平台壳入口文件。

处理原则：

- 这里是历史归档区，不是当前 Metro AppPack 的开发入口。
- 如果需要继续抽取行业资产，应优先迁移到顶层 `backend / frontend / pack / runtime / scripts`。
- 若未来确认某些归档内容再无价值，可以在完成比对后分批删除；当前阶段先保留。
