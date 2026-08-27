import os
import re
import hashlib
from fastapi import UploadFile
from pathlib import Path, PurePath

from app.exception.errors import FileSizeInvalidException, ReadFileError
from app.utils.file_size import FileSize
from app.constant.value.file import SMALL_FILE_MAX_SIZE, MAX_FILE_NAME_LENGTH

# 增加对 ASCII 控制字符 (0-31) 以及 127 (DEL) 的拦截
INVALID_CHARS_PATTERN = re.compile(r'[\x00-\x1f\x7f\\/:*?"<>|]')

WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9"
}

# 排除 Windows 禁用的 9 个字符以及 ASCII 控制字符 (0-31, 127)
INVALID_DIR_CHARS_PATTERN = re.compile(r'[\x00-\x1f\x7f\\/:*?"<>|]')

# Windows 文件夹不能使用这些保留字
WINDOWS_RESERVED_DIR = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9"
}


def get_file_md5(file_path: Path):
    md5 = hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            md5.update(chunk)
    return md5.hexdigest()


async def get_file_bytes(upload_file: UploadFile, max_size: FileSize) -> bytes:
    file_bytes = await upload_file.read()
    if len(file_bytes) > max_size:
        raise FileSizeInvalidException(except_size=f"less than{max_size}", actual_size=str(len(file_bytes)))
    return file_bytes


def save_file_by_bytes(file_bytes: bytes, path_with_name: Path):
    with open(path_with_name, "wb") as f:
        f.write(file_bytes)


def read_small_file_safe(target_path: Path, max_size: FileSize = FileSize(SMALL_FILE_MAX_SIZE, "B")) -> bytes:
    """安全读取小文件，限制大小，防止OOM"""
    try:
        file_size = FileSize(os.path.getsize(target_path), "B")
        if file_size > max_size:
            raise ValueError(f"file size too big,the max size is {max_size} bytes")

        with open(target_path, "rb") as f:
            return f.read()
    except Exception as e:
        raise ReadFileError(file_path=target_path, detail=e)


def is_valid_filename(filename: str) -> bool:
    # 边界检查（判空）
    if not filename:
        return False

    if len(filename) > MAX_FILE_NAME_LENGTH:
        return False

    # 长度检查：同时限制字符数(Windows/Mac)和UTF-8字节数(Linux)
    if len(filename) > 255 or len(filename.encode('utf-8')) > 255:
        return False

    # 检查非法字符及控制字符
    if INVALID_CHARS_PATTERN.search(filename):
        return False

    # 检查 Windows 特殊禁用情况（首尾空格或点）
    # Windows 会自动截断文件名首尾的空格和点，这会导致实际生成的文件名与预期不符
    if filename.startswith(' ') or filename.endswith(' ') or filename.endswith('.'):
        return False

    if filename in ('.', '..'):
        return False

    # Windows 保留字检查
    # 使用 PurePath 提取纯主文件名（不带最后的后缀）
    stem = PurePath(filename).stem
    # 针对类似 con.tar.gz 的多重后缀，切分出最原始的根名字
    base_name = stem.split('.')[0].upper()
    if base_name in WINDOWS_RESERVED:
        return False

    return True


def is_valid_dirname(dirname: str) -> bool:
    # 边界检查（判空）
    if not dirname:
        return False

    # 长度检查：单个目录名通常限制在 255 个字符/字节以内
    if len(dirname) > 255 or len(dirname.encode('utf-8')) > 255:
        return False

    # 检查非法字符及控制字符
    if INVALID_DIR_CHARS_PATTERN.search(dirname):
        return False

    # 检查 Windows 特殊禁用情况
    # Windows 会自动剥离文件夹名首尾的空格和末尾的点。
    # 如果允许 "test. " 或 "test."，在 Windows 下会变成 "test"，容易引发路径解析混乱。
    if dirname.startswith(' ') or dirname.endswith(' ') or dirname.endswith('.'):
        return False

    # 5. 排除相对路径指示符
    if dirname in ('.', '..'):
        return False

    # 保留字检查
    # 文件夹没有类似 .txt 的标准后缀，直接转大写全字匹配即可
    if dirname.upper() in WINDOWS_RESERVED_DIR:
        return False

    return True
