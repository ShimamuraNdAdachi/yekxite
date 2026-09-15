def ensure_valid_length(max_length: int, *, upper_bound: int) -> int:
    """把客户端传入的 max_length 归一到 [1, upper_bound]。
    """
    if 1 <= max_length <= upper_bound:
        return max_length
    return upper_bound
