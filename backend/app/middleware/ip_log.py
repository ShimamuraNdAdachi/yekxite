from starlette.requests import Request

from app.core.logger import api_logger
from app.utils.ip import get_real_ip


# class IPMiddleware:
#     """IP 记录中间件"""
#
#     def __init__(self, app: FastAPI):
#         self.app = app
#
#     async def __call__(self, request: Request, call_next):
#         client_ip = get_real_ip(request)
#
#         # 记录日志
#         api_logger.info(f"[IP中间件] IP={client_ip} | 路径={request.url.path}")
#
#         # 继续处理请求
#         response = await call_next(request)
#         return response


async def ip_logger_middleware(request: Request, call_next):
    client_ip = get_real_ip(request)

    # 将IP存入request.state，全局可访问
    request.state.client_ip = client_ip
    # 记录日志
    api_logger.info(f"[IP中间件] IP={client_ip} | 路径={request.url.path}")

    # 继续处理请求
    response = await call_next(request)
    return response
