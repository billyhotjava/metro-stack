from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class TaskDefinition:
    task_id: str
    name: str
    stage: str
    script: str
    description: str
    raw_dir: str | None = None


def _task(
    task_id: str,
    stage: str,
    script: str,
    name: str,
    description: str,
    raw_dir: str | None = None,
) -> TaskDefinition:
    return TaskDefinition(task_id=task_id, stage=stage, script=script, name=name, description=description, raw_dir=raw_dir)


TASKS: list[TaskDefinition] = [
    _task("P0-01", "P0", "run-p0-01-baseline.sh", "数据契约校验", "6 文件契约校验与质量基线"),
    _task("P0-02", "P0", "run-p0-02-dataset-build.sh", "样本构建", "多文件融合、窗口切分与标准化样本输出", "p0-02"),
    _task("P0-03", "P0", "run-p0-03-train-lstm-ae.sh", "LSTM-AE 基线训练", "工业多变量时序异常检测模型训练", "p0-03"),
    _task("P0-04", "P0", "run-p0-04-offline-score-alerts.sh", "离线评分与告警", "离线评分、告警输出与启动链路门禁", "p0-04"),
    _task("P1-01", "P1", "run-p1-01-weak-label-bootstrap.sh", "弱标签引导", "由运维信号引导标签资产构建", "p1-01"),
    _task("P1-02", "P1", "run-p1-02-threshold-lab.sh", "阈值实验室", "POT/EWMA/Hysteresis 组合策略", "p1-02"),
    _task("P1-03", "P1", "run-p1-03-alert-denoise.sh", "告警去噪", "告警去抖与事件聚合", "p1-03"),
    _task("P1-04", "P1", "run-p1-04-lstm-family-compare.sh", "LSTM 家族对比", "LSTM/GRU/BiLSTM 等模型家族对比", "p1-04"),
    _task("P1-05", "P1", "run-p1-05-hyperparam-search.sh", "超参数搜索", "对标 67.7% 的自动化搜索与评估", "p1-05"),
    _task("P2-01", "P2", "run-p2-01-spark-batch-v2.sh", "Spark 批处理训练", "Spark 分层样本与训练流水线", "p2-01"),
    _task("P2-02", "P2", "run-p2-02-flink-hotload-v2.sh", "Flink 流式评分", "流式评分与阈值热更新", "p2-02"),
    _task("P2-03", "P2", "run-p2-03-drift-retrain-v2.sh", "漂移与重训", "漂移检测与自动重训闭环", "p2-03"),
    _task("P2-04", "P2", "run-p2-04-model-governance-v2.sh", "模型治理", "发布门禁、灰度与回滚", "p2-04"),
    _task("P3-01", "P3", "run-p3-01-root-cause-v2.sh", "根因解释", "异常解释与特征归因", "p3-01"),
    _task("P3-02", "P3", "run-p3-02-ops-feedback-loop-v2.sh", "反馈闭环", "运维工单反馈与策略回写", "p3-02"),
    _task("P3-03", "P3", "run-p3-03-rollout-capacity-v2.sh", "规模推广与容量", "多线路推广、容量压测与预算", "p3-03"),
    _task("P3-04", "P3", "run-p3-04-acceptance-gate-v2.sh", "验收门禁", "v3.0.1 统一验收标准", "p3-04"),
]

TASK_BY_ID: dict[str, TaskDefinition] = {item.task_id: item for item in TASKS}
STAGES: list[str] = ["P0", "P1", "P2", "P3"]
TASK_IDS_BY_STAGE: dict[str, list[str]] = {
    stage: [item.task_id for item in TASKS if item.stage == stage] for stage in STAGES
}


def resolve_script_path(scripts_dir: Path, task_id: str) -> Path:
    task = TASK_BY_ID[task_id]
    return scripts_dir / task.script
