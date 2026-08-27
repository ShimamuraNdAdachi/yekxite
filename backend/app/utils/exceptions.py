def get_full_exception(exc):
    """获取完整异常信息（包含异常链）"""
    msg = str(exc)
    # 取出原始异常（raise A from B 里的 B）
    cause = exc.__cause__
    while cause:
        msg += f" | full exception：{str(cause)}"
        cause = cause.__cause__
    return msg
