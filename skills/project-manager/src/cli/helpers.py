#!/usr/bin/env python3
"""CLI 辅助函数（阶段与审批相关）。"""
import datetime
import json
import os
import sys

from src.utils.error_codes import (
    ERR_PHASE_INVALID_TRANSITION,
    ERR_PHASE_NOT_FOUND,
    ERR_PHASE_ROLLBACK,
    ERR_PHASE_SKIP,
)


def exit_phase_value_error(err: ValueError) -> None:
    """将 advance_phase 的 ValueError 映射为 REQ-005 退出码。"""
    msg = str(err)
    if "无效的阶段名称" in msg:
        sys.exit(ERR_PHASE_NOT_FOUND)
    if "不允许回退" in msg:
        sys.exit(ERR_PHASE_ROLLBACK)
    if "不允许跳过" in msg:
        sys.exit(ERR_PHASE_SKIP)
    sys.exit(ERR_PHASE_INVALID_TRANSITION)


# approve/check 子命令使用的阶段名（与 artifact 门禁一致）
# 与工作流 PHASE_ORDER（architect/code/review…）不同，不可混用。
_APPROVE_PHASE_TO_NEXT_WORKFLOW = {
    "discovery": "requirement",
    "requirement": "architect",
    "design": "code",
    "dev": "review",
    "test": "approve",
}


def next_workflow_phase_after_approve(approved_phase: str):
    """
    将 `pm approve --phase <x>` 中的 x 映射为 `advance_phase(new_phase=…)` 使用的工作流阶段名。

    见 docs/requirements（REQ-003）：CLI 仍为 design/dev/test 命名，内核为 architect/code/review。
    """
    if not approved_phase:
        return None
    key = approved_phase.strip()
    if key not in _APPROVE_PHASE_TO_NEXT_WORKFLOW:
        raise ValueError(
            f"Invalid approve phase: {approved_phase!r}. "
            f"Expected one of: {list(_APPROVE_PHASE_TO_NEXT_WORKFLOW)}"
        )
    return _APPROVE_PHASE_TO_NEXT_WORKFLOW[key]


def get_next_phase(current_phase):
    """根据当前**工作流**阶段名确定下一阶段（用于已处于 PHASE_ORDER 上的状态）。"""
    phase_order = [
        "discovery", "requirement", "architect", "code", "review", "approve", "merge"
    ]

    if current_phase is None:
        return phase_order[0]

    try:
        idx = phase_order.index(current_phase)
        if idx + 1 < len(phase_order):
            return phase_order[idx + 1]
        return None
    except ValueError:
        raise ValueError(
            f"Invalid phase: {current_phase}. Valid phases: {phase_order}"
        ) from None


def get_current_session_id() -> str:
    """获取当前会话 ID。"""
    return os.getenv("PM_CURRENT_SESSION", "agent:pm:main")


def write_approval_history(wf, phase, result) -> None:
    """写入审核历史到 approval_history.json。"""
    history_path = wf.approval_history_file
    history = []
    if history_path.exists():
        with open(history_path, "r", encoding="utf-8") as f:
            history = json.load(f)

    history.append({
        "phase": phase,
        "approver": "Human Expert",
        "timestamp": datetime.datetime.utcnow().isoformat(),
        "status": "APPROVED",
        "items_reviewed": result.items_reviewed,
        "review_score": result.score if hasattr(result, "score") else None,
    })

    with open(history_path, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)
