from fastapi import Request


def get_real_ip(request: Request):
    """
    获取客户端真实IP
    优先读取 X-Forwarded-For 请求头（代理场景）
    无代理时直接返回 client.host
    """
    # 从请求头获取真实IP（多个IP取第一个）
    x_forwarded_for = request.headers.get("X-Forwarded-For")
    if x_forwarded_for:
        real_ip = x_forwarded_for.split(",")[0].strip()
        return real_ip

    # 无代理时直接返回
    return request.client.host
