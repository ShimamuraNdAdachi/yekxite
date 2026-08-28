import time

from starlette.requests import Request

from app.core.logger import api_logger
from app.utils.ip import get_real_ip


async def ip_logger_middleware(request: Request, call_next):
    client_ip = get_real_ip(request)

    # 将 IP 存入 request.state，全局可访问
    request.state.client_ip = client_ip

    start_time = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start_time) * 1000

    # 访问日志：记录方法、路径、来源 IP、状态码与耗时
    api_logger.info(
        f"{request.method} {request.url.path} | IP={client_ip} | "
        f"status={response.status_code} | {duration_ms:.2f}ms"
    )

    return response
