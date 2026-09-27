import os
import re

from pathlib import Path
from faker import Faker

from app.core.config import Config
from app.utils.file import get_file_md5

fake = Faker()
USERNAME_PATTERN = r'^[a-zA-Z][a-zA-Z0-9_]{0,14}$'
DEFAULT_CHUNK_SIZE = Config.local_storage.chunk.default_chunk_size


def split_file(file_path: Path, chunk_size: int = DEFAULT_CHUNK_SIZE) -> tuple[list[str], list[str]]:
    """将文件按指定大小分片，并返回分片哈希和文件名列表"""
    file_name = file_path.name
    file_dir = file_path.parent

    part_num = 0
    chunks_hash = []
    part_file_names = []

    with open(file_path, 'rb') as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            part_num += 1
            part_file_name = f"{file_name}.part{part_num:03d}"
            part_file_names.append(part_file_name)

            part_path = file_dir / part_file_name
            with open(part_path, 'wb') as part_file:
                part_file.write(chunk)

            chunks_hash.append(get_file_md5(part_path))

    return chunks_hash, part_file_names


def create_dummy_file(dir_path: Path, filename: str, size_in_bytes: int) -> Path:
    """在指定目录动态创建一个指定大小的测试文件"""
    file_path = dir_path / filename
    # 写入随机字节数据生成指定大小的文件
    with open(file_path, 'wb') as f:
        f.write(os.urandom(size_in_bytes))
    return file_path


def generate_real_username():
    """生成符合规则的真实感用户名"""
    while True:
        # 生成用户名
        username = fake.user_name()
        # 校验是否符合规则
        if re.match(USERNAME_PATTERN, username):
            return username


def register_and_login(client, user_name=None, password="TestPassword", email=None, nick_name=None):
    """注册并登录一个新用户，返回 (user_name, access_token)。"""
    user_name, token_data = register_and_login_with_tokens(
        client, user_name=user_name, password=password, email=email, nick_name=nick_name
    )
    return user_name, token_data["access_token"]


def register_and_login_with_tokens(client, user_name=None, password="TestPassword", email=None, nick_name=None):
    """注册并登录一个新用户，返回 (user_name, 登录接口返回的完整 TokenData)。"""
    from app.constant.url import API_URL, V1_URL, AUTH_URL, SIGN_UP_URL, SIGN_IN_URL

    if user_name is None:
        user_name = generate_real_username()

    reg_url = f"/{API_URL}/{V1_URL}/{AUTH_URL}/{SIGN_UP_URL}"
    payload = {"user_name": user_name, "password": password}
    if email is not None:
        payload["email"] = email
    if nick_name is not None:
        payload["nick_name"] = nick_name

    reg_res = client.post(reg_url, json=payload)
    assert reg_res.status_code == 201, f"register failed: {reg_res.json()}"

    login_url = f"/{API_URL}/{V1_URL}/{AUTH_URL}/{SIGN_IN_URL}"
    login_res = client.post(login_url, json={"unique_identifier": user_name, "password": password})
    assert login_res.status_code == 200, f"login failed: {login_res.json()}"

    return user_name, login_res.json()["data"]
