"""UTC 时间工具（替代已弃用的 datetime.utcnow()，见 Python 3.12+ 弃用说明）。"""
from datetime import datetime, timezone


def utc_now() -> datetime:
    """
    返回当前 UTC 时刻的 **naive** datetime（无时区信息），与历史 JSON 时间戳格式兼容。
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)
