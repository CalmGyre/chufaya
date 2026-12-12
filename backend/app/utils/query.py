"""数据库查询安全辅助函数。"""


def escape_like(value: str) -> str:
    """转义 SQL LIKE 通配符（% / _ / \\），防止通配符注入与意外全表匹配。"""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
