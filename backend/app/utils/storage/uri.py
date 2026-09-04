def parse_storage_uri(uri: str) -> tuple[str, str]:
    """将存储 uri 解析为 (source, object_key)。

    存储 uri 格式为 `{source}/{object_key}`（OSS 下 source 即 bucket）。
    无 "/" 时返回 ("", uri)，由下游回退到默认 bucket 配置。
    """
    if "/" not in uri:
        return "", uri
    source, object_key = uri.split("/", 1)
    return source, object_key
