import ipaddress
from functools import lru_cache

from fastapi import Request

from app.core.config import Config

UNKNOWN_IP = "unknown"


@lru_cache(maxsize=None)
def _trusted_networks(entries: tuple[str, ...]) -> tuple[
    ipaddress.IPv4Network | ipaddress.IPv6Network, ...]:
    """把配置里的 IP/CIDR 解析成网络对象，无法解析的项忽略（配置错误时按不可信处理）。"""
    networks = []
    for entry in entries:
        try:
            networks.append(ipaddress.ip_network(entry, strict=False))
        except ValueError:
            continue
    return tuple(networks)


def _parse_ip(value: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        return ipaddress.ip_address(value)
    except ValueError:
        return None


def _is_trusted(ip: ipaddress.IPv4Address | ipaddress.IPv6Address, networks) -> bool:
    return any(ip in network for network in networks)


def get_real_ip(request: Request) -> str:
    """
    获取客户端真实 IP。

    直连对端 request.client.host 由 ASGI 服务器从 TCP 连接得出，客户端无法伪造，
    因此始终可信。仅当对端本身是可信反向代理（app.trusted_proxies）时才参考
    X-Forwarded-For，并从右向左取第一个非代理地址——那才是代理链真实记录的客户端。
    对端不可信时完全忽略转发头，避免客户端伪造 IP 污染 security_logger 的溯源信息。
    """
    client = getattr(request, "client", None)
    peer = getattr(client, "host", None) if client is not None else None
    if not peer:
        return UNKNOWN_IP

    networks = _trusted_networks(tuple(Config.app.trusted_proxies))
    peer_ip = _parse_ip(peer)
    if peer_ip is None or not _is_trusted(peer_ip, networks):
        return peer

    forwarded = request.headers.get("X-Forwarded-For")
    if not forwarded:
        return peer

    for candidate in reversed(forwarded.split(",")):
        candidate = candidate.strip()
        if not candidate:
            continue
        candidate_ip = _parse_ip(candidate)
        if candidate_ip is None:
            # 链中出现非法项，转发链已不可信，退回直连对端
            return peer
        if not _is_trusted(candidate_ip, networks):
            return str(candidate_ip)

    # 整条链都是可信代理，无可信客户端信息，退回直连对端
    return peer
