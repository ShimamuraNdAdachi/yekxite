from enum import StrEnum


class StorageType(StrEnum):
    LOCAL = "local"
    DATABASE = "database"
    OSS = "oss"
    WEB = "web"
    WEBDAV = "webdav"
