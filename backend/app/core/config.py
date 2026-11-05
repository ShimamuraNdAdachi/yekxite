import json
import warnings

import yaml
from typing import Any
from pydantic_settings import BaseSettings, SettingsConfigDict, PydanticBaseSettingsSource
from pydantic import BaseModel, PrivateAttr, model_validator
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent.parent


def build_master_keyring(
        encoded: str | None,
        legacy: str | None,
        *,
        required_version: int,
) -> dict[int, str]:
    """解析 E2EE 主密钥 ring。

    优先使用 ``E2EE_MASTER_KEYS``（JSON 对象，键为版本号字符串），
    并保留旧版单密钥 ``E2EE_MASTER_KEY`` 作为 v1 兼容回退：

    - 未配置 ``E2EE_MASTER_KEYS``：``E2EE_MASTER_KEY`` 即 v1；
    - 已配置 ``E2EE_MASTER_KEYS`` 但其中没有 v1，而旧变量仍在：旧变量补为 v1，
      便于「保留旧变量、只新增新版本」的滚动轮换；
    - 两者都声明了 v1 且值不同：以 ``E2EE_MASTER_KEYS`` 为准并告警。

    ``required_version``（当前写入版本）必须存在于 ring 中，否则启动即失败。
    """
    legacy_secret = legacy if legacy and legacy.strip() else None
    encoded_ring = (encoded or "").strip() or None

    if encoded_ring is None:
        if legacy_secret is None:
            raise ValueError(
                "E2EE master key is not configured: set E2EE_MASTER_KEYS "
                '(JSON keyring, e.g. {"1": "<secret>"}) or legacy E2EE_MASTER_KEY'
            )
        keyring = {1: legacy_secret}
    else:
        try:
            data = json.loads(encoded_ring)
        except json.JSONDecodeError as exc:
            raise ValueError(f"E2EE_MASTER_KEYS is not valid JSON: {exc}") from exc

        if not isinstance(data, dict) or not data:
            raise ValueError(
                'E2EE_MASTER_KEYS must be a non-empty JSON object, e.g. {"1": "<secret>"}'
            )

        keyring: dict[int, str] = {}
        for raw_version, secret in data.items():
            try:
                version = int(raw_version)
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"E2EE_MASTER_KEYS contains a non-integer key version: {raw_version!r}"
                ) from exc
            if version < 1:
                raise ValueError(
                    f"E2EE_MASTER_KEYS key version must be >= 1, got {version}"
                )
            if not isinstance(secret, str) or not secret.strip():
                raise ValueError(
                    f"E2EE_MASTER_KEYS[{version}] must be a non-empty string secret"
                )
            keyring[version] = secret

        if legacy_secret is not None:
            if 1 not in keyring:
                keyring[1] = legacy_secret
            elif keyring[1] != legacy_secret:
                warnings.warn(
                    "E2EE_MASTER_KEY differs from E2EE_MASTER_KEYS[1]; "
                    "E2EE_MASTER_KEYS takes precedence and the legacy value is ignored",
                    stacklevel=2,
                )

    if required_version not in keyring:
        raise ValueError(
            f"encryption.master_key_version ({required_version}) is not present in the "
            f"E2EE master keyring (configured versions: {sorted(keyring)}); "
            "add the key before switching the write version"
        )
    return keyring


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


class ChunkConfig(BaseModel):
    default_chunk_size: int
    default_max_file_size: int
    default_max_chunks: int


class UploadConfig(BaseModel):
    # 秒传总开关：关闭后所有上传（含加密文件）都不参与去重，
    # 优先级高于 encryption.dedup_enabled_for_encrypted
    instant_upload_enabled: bool = True
    default_file_upload_session_expiry: int
    user_max_upload_sessions: int
    # 秒传持有证明：抽样读取的块大小、挑战过期时间
    instant_upload_proof_block_size: int
    instant_upload_proof_expiry: int
    # 秒传命中限流：窗口内每用户/每哈希最大命中次数（压制哈希 oracle）
    instant_upload_proof_rate_window: int
    instant_upload_proof_max_attempts: int
    instant_upload_proof_max_attempts_per_hash: int
    chunk: ChunkConfig


class LocalStorageConfig(BaseModel):
    file_local_storage_dir: str


class CleanupConfig(BaseModel):
    expired_tokens_clean_up_time: int
    # 未完成分片上传的清理间隔（秒）：超过任务过期时间的分片会被 abort
    stale_multipart_clean_up_time: int


class EncryptionConfig(BaseModel):
    enabled: bool
    algorithm: str
    # 当前写入版本：新 DEK 用该版本主密钥包裹；解包时按 file_encryption.key_version 分派。
    # keyring 由 Configuration.E2EE_MASTER_KEYS（或旧版 E2EE_MASTER_KEY）提供。
    master_key_version: int
    # OSS 非末块分片最小 100KiB
    min_part_size: int
    # 客户端加密分块大小（须与 upload.chunk.default_chunk_size 一致，见下方校验）
    default_chunk_size: int
    default_part_url_batch_size: int
    max_part_url_batch_size: int
    # 加密文件去重的预留开关，默认关闭。当前即使开启也不生效：加密文件不存明文
    # hash，命中只可能是明文对象，复用会造成静默加密降级，服务端会回退为正常加密上传。
    # 总开关 upload.instant_upload_enabled 关闭时更是一律禁用。
    dedup_enabled_for_encrypted: bool = False

    @model_validator(mode="after")
    def _check_chunk_layout(self) -> "EncryptionConfig":
        """校验加密分块布局：分块过小会被 OSS 拒绝，批次超上限会让 /part-urls 直接报错。"""
        if self.default_chunk_size < self.min_part_size:
            raise ValueError(
                "encryption.default_chunk_size "
                f"({self.default_chunk_size}) must be >= encryption.min_part_size "
                f"({self.min_part_size}), otherwise OSS rejects every non-final part"
            )
        if self.default_part_url_batch_size > self.max_part_url_batch_size:
            raise ValueError(
                "encryption.default_part_url_batch_size "
                f"({self.default_part_url_batch_size}) must not exceed "
                f"encryption.max_part_url_batch_size ({self.max_part_url_batch_size})"
            )
        return self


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
    # 云盘文件加密主密钥 ring：JSON 对象 {"1": "<secret>", "2": "<secret>"}。
    # 只有当前写入版本（encryption.master_key_version）会用于包裹新 DEK；
    # 历史版本保留读取能力，轮换流程见 docs/zh/upload-flow.md。
    E2EE_MASTER_KEYS: str | None = None
    # 旧版单密钥配置：兼容已有 .env，未配置 E2EE_MASTER_KEYS 时作为 v1
    E2EE_MASTER_KEY: str | None = None

    OSS_ACCESS_KEY_ID: str
    OSS_ACCESS_KEY_SECRET: str
    ROLE_ARN_FOR_OSS_UPLOAD: str
    OSS_REGION: str
    OSS_BUCKET: str
    OSS_CALLBACK_URL: str

    app: AppConfig
    auth: AuthConfig
    upload: UploadConfig
    local_storage: LocalStorageConfig
    cleanup: CleanupConfig
    oss: OssConfig
    encryption: EncryptionConfig

    _master_keyring: dict[int, str] = PrivateAttr(default_factory=dict)

    @property
    def master_keyring(self) -> dict[int, str]:
        """E2EE 主密钥 ring：``{版本号: 原始密钥}``，启动时已校验当前写入版本存在。"""
        return dict(self._master_keyring)

    @model_validator(mode="after")
    def _build_encryption_keyring(self) -> "Configuration":
        """解析并校验主密钥 ring；缺失当前写入版本时启动直接失败。"""
        self._master_keyring = build_master_keyring(
            self.E2EE_MASTER_KEYS,
            self.E2EE_MASTER_KEY,
            required_version=self.encryption.master_key_version,
        )
        return self

    @model_validator(mode="after")
    def _check_encryption_chunk_consistency(self) -> "Configuration":
        """加密分块大小决定客户端如何切分与分片，必须与明文路径的 chunk 配置一致。

        否则「上传前预校验」用的 chunk_size 与实际加密切分大小会互相矛盾。
        """
        plain_chunk_size = self.upload.chunk.default_chunk_size
        encrypted_chunk_size = self.encryption.default_chunk_size
        if plain_chunk_size != encrypted_chunk_size:
            raise ValueError(
                "upload.chunk.default_chunk_size "
                f"({plain_chunk_size}) must equal "
                f"encryption.default_chunk_size ({encrypted_chunk_size})"
            )
        return self

    def is_instant_upload_enabled(self, *, encrypted: bool = False) -> bool:
        """返回配置层面的秒传去重策略。

        优先级：``upload.instant_upload_enabled``（总开关）
        > ``encryption.dedup_enabled_for_encrypted``（仅加密上传）。

        总开关关闭时，无论加密去重开关如何配置都不参与秒传；总开关开启时，
        明文上传参与去重，加密上传再由 ``dedup_enabled_for_encrypted`` 决定。
        注意：加密上传即使此处返回 True，服务层也会因「复用明文对象会造成静默
        加密降级」而回退为正常加密上传（见 FileUploadService.register_upload_task）。
        """
        if not self.upload.instant_upload_enabled:
            return False
        return (not encrypted) or self.encryption.dedup_enabled_for_encrypted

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
    print(Config.upload.user_max_upload_sessions)
