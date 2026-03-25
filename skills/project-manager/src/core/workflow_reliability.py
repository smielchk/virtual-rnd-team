#!/usr/bin/env python3
"""
[REQ-003/004] 工作流可靠性扩展：阶段推进、checkpoint、会话恢复。

与物理编排（staging、审批、发布）解耦，由 WorkflowManager 通过 Mixin 组合接入。
"""
from __future__ import annotations

import json
import logging
import os
import time
from typing import Any, Dict, List, Optional

from src.utils.utc_time import utc_now

logger = logging.getLogger(__name__)


class WorkflowReliabilityMixin:
    """
    提供 get_current_state / recover_state / advance_phase 及参数校验、checkpoint 清理。
    期望宿主类提供：state、_load_state、_save_state、logger、session_monitor、retry_dispatcher。
    """

    def _validate_advance_phase_params(
        self,
        new_phase: str,
        session_id: Optional[str],
        context: Optional[Dict],
    ) -> None:
        """
        [REQ-004 §4.3] 验证 advance_phase 参数

        Args:
            new_phase: 新阶段名称
            session_id: Session ID
            context: 上下文信息

        Raises:
            ValueError: 参数验证失败
        """
        if not new_phase or not new_phase.strip():
            raise ValueError("phase 不能为空")

        if session_id is not None:
            if not session_id or not session_id.strip():
                raise ValueError("session_id cannot be empty")
            if len(session_id) > 1000:
                raise ValueError("session_id too long (max 1000 characters)")

        if context is not None:
            if not isinstance(context, dict):
                raise ValueError("context must be a dictionary")
            try:
                json.dumps(context)
            except (TypeError, ValueError) as e:
                raise ValueError(f"context is not JSON serializable: {e}")

    def _cleanup_checkpoints(self, max_count: int = 100, max_age_days: int = 30) -> None:
        """
        [REQ-004 §4.5] 清理旧的 checkpoint 记录

        策略：保留最近 N 条，删除超过 M 天的记录
        """
        if "checkpoints" not in self.state:
            return

        checkpoints = self.state["checkpoints"]
        if not checkpoints:
            return

        now = time.time()
        max_age_seconds = max_age_days * 24 * 3600
        force_extra_seconds = 60 * 24 * 3600

        def _within_age(cp: Dict) -> bool:
            ts = cp.get("timestamp", 0)
            age = now - ts
            if cp.get("status") == "FORCE_ADVANCED":
                return age < max_age_seconds + force_extra_seconds
            return age < max_age_seconds

        within_age = [cp for cp in checkpoints if _within_age(cp)]
        result = within_age[-max_count:] if len(within_age) > max_count else within_age
        result.sort(key=lambda x: x.get("timestamp", 0))

        if len(result) < len(checkpoints):
            removed_count = len(checkpoints) - len(result)
            self.logger.info(f"[REQ-004] 清理了 {removed_count} 个旧 checkpoint")

        self.state["checkpoints"] = result

    def get_current_state(self) -> Dict:
        """
        获取当前工作流状态。
        """
        if not hasattr(self, "state"):
            self._load_state()

        checkpoints = self.state.get("checkpoints", [])
        last_checkpoint = checkpoints[-1] if checkpoints else None

        return {
            "current_phase": self.state.get("current_phase"),
            "current_session_id": self.state.get("current_session_id"),
            "last_checkpoint": last_checkpoint,
            "all_checkpoints": checkpoints,
        }

    def recover_state(self) -> Dict:
        """
        状态恢复：根据当前状态决定恢复策略。
        """
        current_state = self.get_current_state()
        current_phase = current_state["current_phase"]
        current_session_id = current_state["current_session_id"]

        if not current_session_id:
            return {
                "action": "START_FRESH",
                "phase": current_phase,
                "session_id": None,
                "detail": "没有活跃的 session，从当前阶段开始"
                + (f"（{current_phase}）" if current_phase else "（从头开始）"),
            }

        session = self.session_monitor.get_session(current_session_id)

        if session is None:
            return {
                "action": "START_FRESH",
                "phase": current_phase,
                "session_id": current_session_id,
                "detail": f"Session {current_session_id} 已丢失，需要重新派发",
            }

        session_status = session.get("status")

        if session_status in ["SPAWNED", "RUNNING"]:
            return {
                "action": "CONTINUE_WAITING",
                "phase": current_phase,
                "session_id": current_session_id,
                "detail": f"Session {current_session_id} 仍在运行，继续等待",
            }

        if session_status == "STUCK":
            return {
                "action": "MANUAL_INTERVENTION",
                "phase": current_phase,
                "session_id": current_session_id,
                "detail": f"Session {current_session_id} 已卡住，需要人工介入",
            }

        if session_status == "FAILED":
            can_retry, _ = self.retry_dispatcher.should_retry(current_session_id)
            if can_retry:
                return {
                    "action": "START_FRESH",
                    "phase": current_phase,
                    "session_id": current_session_id,
                    "detail": f"Session {current_session_id} 已失败，需要重新派发（可重试）",
                }
            return {
                "action": "MANUAL_INTERVENTION",
                "phase": current_phase,
                "session_id": current_session_id,
                "detail": f"Session {current_session_id} 已失败且重试次数用尽，需要人工介入",
            }

        if session_status == "COMPLETED":
            return {
                "action": "START_FRESH",
                "phase": current_phase,
                "session_id": current_session_id,
                "detail": f"Session {current_session_id} 已完成，继续下一阶段",
            }

        return {
            "action": "START_FRESH",
            "phase": current_phase,
            "session_id": current_session_id,
            "detail": "未知状态，从头开始",
        }

    def advance_phase(
        self,
        new_phase: str,
        session_id: Optional[str] = None,
        artifacts: Optional[List[str]] = None,
        review_result=None,
        force: bool = False,
        force_reason: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict:
        """
        推进到新阶段，并写入 checkpoint。
        """
        if not hasattr(self, "state"):
            self._load_state()

        self._validate_advance_phase_params(new_phase, session_id, context)

        old_phase = self.state.get("current_phase")

        PHASE_ORDER = ["discovery", "requirement", "architect", "code", "review", "approve", "merge"]

        if new_phase not in PHASE_ORDER:
            raise ValueError(f"无效的阶段名称: {new_phase}。有效阶段: {', '.join(PHASE_ORDER)}")

        if not force:
            if old_phase is None:
                pass
            else:
                if old_phase not in PHASE_ORDER:
                    raise ValueError(
                        f"当前阶段 '{old_phase}' 无效，请检查 workflow_state.json"
                    )
                old_idx = PHASE_ORDER.index(old_phase)
                new_idx = PHASE_ORDER.index(new_phase)

                if new_idx < old_idx:
                    raise ValueError(
                        f"不允许回退到已完成阶段 '{new_phase}'（当前阶段: '{old_phase}'）。"
                        f"如需回退，请使用 --force 参数并说明原因。"
                    )

                if new_idx > old_idx + 1:
                    skipped_phases = PHASE_ORDER[old_idx + 1 : new_idx]
                    raise ValueError(
                        f"不允许跳过中间阶段: {', '.join(skipped_phases)}。"
                        f"如需跳过，请使用 --force 参数并说明原因。"
                    )

        self.state["current_phase"] = new_phase
        self.state["current_session_id"] = session_id

        checkpoint = {
            "checkpoint_id": f"cp_{utc_now().strftime('%Y%m%d_%H%M%S')}_{os.urandom(4).hex()}",
            "phase": old_phase,
            "new_phase": new_phase,
            "timestamp": time.time(),
            "session_id": session_id,
            "context": context or {},
            "artifacts": artifacts or [],
        }

        if review_result is not None:
            checkpoint["status"] = "APPROVED"
            checkpoint["reviewScore"] = getattr(review_result, "score", None)
            checkpoint["reviewRecommendation"] = getattr(review_result, "recommendation", None)
            checkpoint["approvedAt"] = utc_now().isoformat() + "Z"

        if force and force_reason:
            checkpoint["status"] = "FORCE_ADVANCED"
            checkpoint["forceReason"] = force_reason
            checkpoint["forcedAt"] = utc_now().isoformat() + "Z"

        if "checkpoints" not in self.state:
            self.state["checkpoints"] = []

        self.state["checkpoints"].append(checkpoint)
        self._cleanup_checkpoints()

        self.logger.info(
            f"[REQ-004] Checkpoint created: {old_phase} -> {new_phase} "
            f"(checkpoint_id={checkpoint['checkpoint_id']})"
        )

        self._save_state()
        self.logger.info(f"Phase advanced: {old_phase} -> {new_phase}")

        return self.state
