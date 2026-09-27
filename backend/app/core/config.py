import yaml
from typing import Any
from pydantic_settings import BaseSettings, SettingsConfigDict, PydanticBaseSettingsSource
from pydantic import BaseModel
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent.parent


class AppConfig(BaseModel):
    environment: str
    logs_dir: str
    log_level: str | None = None
    # 可信反向代理地址（IP 或 CIDR），仅当直连对端在其中时才信任 X-Forwarded-For
    trusted_proxies: list[str] = []


class AuthConfig(BaseModel):
    default_access_token_expiry: int
    default_refresh_token_expiry: int
    user_max_login_limit: int


class UploadConfig(BaseModel):
    default_file_upload_session_expiry: int
    user_max_upload_sessions: int
    # 秒传持有证明：抽样读取的块大小、挑战过期时间
    instant_upload_proof_block_size: int
    instant_upload_proof_expiry: int
    # 秒传命中限流：窗口内每用户/每哈希最大命中次数（压制哈希 oracle）
    instant_upload_proof_rate_window: int
    instant_upload_proof_max_attempts: int
    instant_upload_proof_max_attempts_per_hash: int


class ChunkConfig(BaseModel):
    default_chunk_size: int
    default_max_file_size: int
    default_max_chunks: int


class LocalStorageConfig(BaseModel):
    file_local_storage_dir: str
    upload: UploadConfig
    chunk: ChunkConfig


class CleanupConfig(BaseModel):
    expired_tokens_clean_up_time: int
    # 未完成分片上传的清理间隔（秒）：超过任务过期时间的分片会被 abort
    stale_multipart_clean_up_time: int


class EncryptionConfig(BaseModel):
    enabled: bool
    algorithm: str
    # 当前主密钥版本；解包时按 file_encryption.key_version 分派，预留轮换能力
    master_key_version: int
    # OSS 非末块分片最小 100KiB
    min_part_size: int
    default_part_url_batch_size: int
    max_part_url_batch_size: int
    # 加密文件默认禁用秒传去重；此开关仅作为后续可选项，默认关闭
    dedup_enabled_for_encrypted: bool = False


class OssConfig(BaseModel):
    signature_expiry: int
    public_key_hosts: list[str]
    service_endpoint: str
    security_token_endpoint: str


# import os
# os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///dev.db"
class YamlConfigSettingsSource(PydanticBaseSettingsSource):

    def __init__(self, settings_cls):
        super().__init__(settings_cls)

        config_path = BASE_DIR / "config.yml"

        with config_path.open("r", encoding="utf-8") as f:
            self.yaml_data = yaml.safe_load(f) or {}

    def __call__(self) -> dict[str, Any]:
        # with open(str(BASE_DIR / "config.yml"), "r", encoding="utf-8") as f:
        #     data = yaml.safe_load(f) or {}
        return self.yaml_data

    def get_field_value(
            self,
            field,
            field_name: str,
    ) -> tuple[Any, str, bool]:
        return None, field_name, False


class Configuration(BaseSettings):
    model_config = SettingsConfigDict(
        # Use top level .env file (one level above ./backend/)
        env_file=str(BASE_DIR / ".env"),
        env_ignore_empty=True,
        extra="ignore",
        env_file_encoding="utf-8",
        env_nested_delimiter="__"
    )

    @classmethod
    def settings_customise_sources(
            cls,
            settings_cls,
            init_settings,
            env_settings,
            dotenv_settings,
            file_secret_settings,
    ):
        return (
            init_settings,
            env_settings,
            dotenv_settings,
            YamlConfigSettingsSource(settings_cls),
            file_secret_settings
        )

    # 敏感配置,读取自.env
    DATABASE_URL: str
    JWT_SECRET_KEY: str
    ID_SECRET_SALT: str
    ARTICLE_ENCRYPTION_KEY: str
    # 云盘文件加密主密钥：用于包裹每个文件的 DEK（服务端托管密钥模型）
    E2EE_MASTER_KEY: str

    OSS_ACCESS_KEY_ID: str
    OSS_ACCESS_KEY_SECRET: str
    ROLE_ARN_FOR_OSS_UPLOAD: str
    OSS_REGION: str
    OSS_BUCKET: str
    OSS_CALLBACK_URL: str

    app: AppConfig
    auth: AuthConfig
    local_storage: LocalStorageConfig
    cleanup: CleanupConfig
    oss: OssConfig
    encryption: EncryptionConfig

    # 非敏感配置,读取自yml文件
    # DEFAULT_ACCESS_TOKEN_EXPIRY: int = 3600  # seconds
    # DEFAULT_REFRESH_TOKEN_EXPIRY: int = 3600*24  # seconds
    # USER_MAX_LOGIN_LIMIT: int = 10  #
    # ENVIRONMENT: str = "dev"  #
    # LOGS_DIR: str = str(BASE_DIR / "logs")  #

    # DEFAULT_FILE_UPLOAD_SESSION_EXPIRY: int = 2 * 3600  # seconds
    # USER_MAX_UPLOAD_SESSIONS: int = 100  #
    # FILE_LOCAL_STORAGE_DIR: str = str(BASE_DIR / "files")  #
    # SHARD_FILES_TEMP_DIR: str = str(BASE_DIR / "chunks_temp")  #
    # DEFAULT_CHUNK_SIZE: int = 5 * 1024 * 1024  # B
    # DEFAULT_MAX_FILE_SIZE: int = 50 * 1024 * 1024 * 1024  #
    # DEFAULT_MAX_CHUNKS: int = 10000  #

    # TEMP_SHARD_FILES_CLEAN_UP_TIME: int = 1 * 3600  # seconds
    # EXPIRED_TOKENS_CLEAN_UP_TIME: int = 10  # seconds
    # EXPIRED_UPLOAD_SESSIONS_CLEAN_UP_TIME: int = 10  #

    # ALIYUN_CLOUD_SERVICE_ENDPOINT: str = "aliyuncs.com"
    # ALIYUN_SECURITY_TOKEN_ENDPOINT: str = "sts.aliyuncs.com"

    # OSS_SIGNATURE_EXPIRY: int = 3 * 3600


Config = Configuration()

if __name__ == "__main__":
    print("Config dir", __file__)
    print("project base dir:", BASE_DIR)
    print(".env absolute dir:", BASE_DIR / ".env")
    print(Config.local_storage.upload.user_max_upload_sessions)
