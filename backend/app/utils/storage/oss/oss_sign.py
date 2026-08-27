import base64
import json
import hmac
import hashlib


def encode_oss_callback(callback_params):
    """
    对回调参数进行Base64编码。

    :param callback_params: 回调参数字典
    :return: Base64编码后的字符串
    """
    cb_str = json.dumps(callback_params).strip()
    return base64.b64encode(cb_str.encode()).decode()


def hmacsha256(key: bytes, data: str) -> bytes:
    """
    计算HMAC-SHA256哈希值的函数

    :param key: 用于计算哈希的密钥，字节类型
    :param data: 要进行哈希计算的数据，字符串类型
    :return: 计算得到的HMAC-SHA256哈希值，字节类型
    """
    try:
        mac = hmac.new(key, data.encode(), hashlib.sha256)
        hmacBytes = mac.digest()
        return hmacBytes
    except Exception as e:
        raise RuntimeError(f"Failed to calculate HMAC-SHA256 due to {e}")
