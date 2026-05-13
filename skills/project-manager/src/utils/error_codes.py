#!/usr/bin/env python3
"""
REQ-005: 错误码常量定义

与 docs/error_codes.md 保持一致。

错误码分区规范：
- 0-9: 通用错误（0=成功, 1=参数错误, 2=资源不存在, 5=内部错误）
- 10-19: Session 管理（10=已存在, 11=不存在, 12=状态非法）
- 20-29: Retry/重派（20=重试超限, 21=不可重试）
- 30-39: Phase/阶段（30=转换非法, 31=阶段不存在）
- 40-49: State/状态文件（40=不存在, 41=损坏）
"""

# 通用错误码 (0-9)
SUCCESS = 0
ERR_PARAM_INVALID = 1      # 参数错误
ERR_RESOURCE_NOT_FOUND = 2  # 资源不存在
ERR_INTERNAL = 5           # 内部错误

# Session 管理错误码 (10-19)
ERR_SESSION_EXISTS = 10      # session_id 已存在
ERR_SESSION_NOT_FOUND = 11   # session_id 不存在
ERR_SESSION_INVALID_STATE = 12  # 状态转换非法
ERR_SESSION_STUCK = 13      # STUCK session 无法恢复

# Retry/重派错误码 (20-29)
ERR_RETRY_LIMIT = 20        # 达到最大重试次数
ERR_RETRY_NOT_ALLOWED = 21  # 错误类型不支持重试
ERR_RETRY_PREPARE_FAILED = 22  # 重派准备失败
ERR_RETRY_NOTIFY_FAILED = 23   # 通知生成失败

# Phase/阶段错误码 (30-39)
ERR_PHASE_INVALID_TRANSITION = 30  # 非法阶段转换
ERR_PHASE_NOT_FOUND = 31         # 阶段不存在
ERR_PHASE_ROLLBACK = 32          # 阶段不允许回退
ERR_PHASE_SKIP = 33              # 阶段不允许跳过
ERR_PHASE_RECOVER_FAILED = 34    # 状态恢复失败
ERR_PHASE_APPROVE_FAILED = 35    # approve 审核失败

# State/状态文件错误码 (40-49)
ERR_STATE_NOT_FOUND = 40    # 文件不存在
ERR_STATE_CORRUPTED = 41    # 文件损坏
ERR_STATE_DISK_FULL = 42    # 磁盘空间不足
ERR_STATE_PERMISSION = 43    # 文件权限不足
ERR_STATE_CONFLICT = 44     # 并发写入冲突
ERR_STATE_MIGRATION = 45    # 数据迁移失败


def get_error_message(code: int) -> str:
    """获取错误码对应的说明信息"""
    messages = {
        SUCCESS: "成功",
        ERR_PARAM_INVALID: "参数错误",
        ERR_RESOURCE_NOT_FOUND: "资源不存在",
        ERR_INTERNAL: "内部错误",
        ERR_SESSION_EXISTS: "session_id 已存在",
        ERR_SESSION_NOT_FOUND: "session_id 不存在",
        ERR_SESSION_INVALID_STATE: "状态转换非法",
        ERR_SESSION_STUCK: "STUCK session 无法恢复",
        ERR_RETRY_LIMIT: "达到最大重试次数",
        ERR_RETRY_NOT_ALLOWED: "错误类型不支持重试",
        ERR_RETRY_PREPARE_FAILED: "重派准备失败",
        ERR_RETRY_NOTIFY_FAILED: "通知生成失败",
        ERR_PHASE_INVALID_TRANSITION: "非法阶段转换",
        ERR_PHASE_NOT_FOUND: "阶段不存在",
        ERR_PHASE_ROLLBACK: "阶段不允许回退",
        ERR_PHASE_SKIP: "阶段不允许跳过",
        ERR_PHASE_RECOVER_FAILED: "状态恢复失败",
        ERR_PHASE_APPROVE_FAILED: "approve 审核失败",
        ERR_STATE_NOT_FOUND: "文件不存在",
        ERR_STATE_CORRUPTED: "文件损坏",
        ERR_STATE_DISK_FULL: "磁盘空间不足",
        ERR_STATE_PERMISSION: "文件权限不足",
        ERR_STATE_CONFLICT: "并发写入冲突",
        ERR_STATE_MIGRATION: "数据迁移失败",
    }
    return messages.get(code, f"未知错误码: {code}")
