from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


ExecutionMode = Literal["task", "stage"]


@dataclass(frozen=True)
class SkillDefinition:
    skill_id: str
    display_name: str
    description: str
    execution_mode: ExecutionMode
    target: str


SKILLS: list[SkillDefinition] = [
    SkillDefinition(
        skill_id="metro-contract-validate",
        display_name="Metro Contract Validate",
        description="Validate metro telemetry contracts and baseline raw file quality.",
        execution_mode="task",
        target="P0-01",
    ),
    SkillDefinition(
        skill_id="metro-dataset-build",
        display_name="Metro Dataset Build",
        description="Build normalized metro datasets for training and scoring.",
        execution_mode="task",
        target="P0-02",
    ),
    SkillDefinition(
        skill_id="metro-model-train",
        display_name="Metro Model Train",
        description="Train baseline anomaly detection models for metro devices.",
        execution_mode="task",
        target="P0-03",
    ),
    SkillDefinition(
        skill_id="metro-alert-score",
        display_name="Metro Alert Score",
        description="Run offline anomaly scoring and produce alert candidates.",
        execution_mode="task",
        target="P0-04",
    ),
    SkillDefinition(
        skill_id="metro-threshold-tune",
        display_name="Metro Threshold Tune",
        description="Tune threshold and hysteresis strategy for metro alerting.",
        execution_mode="task",
        target="P1-02",
    ),
    SkillDefinition(
        skill_id="metro-drift-retrain",
        display_name="Metro Drift Retrain",
        description="Detect drift and retrain candidate models.",
        execution_mode="task",
        target="P2-03",
    ),
    SkillDefinition(
        skill_id="metro-root-cause-explain",
        display_name="Metro Root Cause Explain",
        description="Generate anomaly explanations and root-cause evidence.",
        execution_mode="task",
        target="P3-01",
    ),
    SkillDefinition(
        skill_id="metro-ops-feedback-loop",
        display_name="Metro Ops Feedback Loop",
        description="Write back operations feedback into model and policy assets.",
        execution_mode="task",
        target="P3-02",
    ),
    SkillDefinition(
        skill_id="metro-rollout-capacity",
        display_name="Metro Rollout Capacity",
        description="Evaluate multi-line rollout, capacity, and budget readiness.",
        execution_mode="task",
        target="P3-03",
    ),
    SkillDefinition(
        skill_id="metro-acceptance-gate",
        display_name="Metro Acceptance Gate",
        description="Run the v3.0.1 metro acceptance checklist and gate outputs.",
        execution_mode="task",
        target="P3-04",
    ),
]


SKILL_BY_ID: dict[str, SkillDefinition] = {item.skill_id: item for item in SKILLS}
