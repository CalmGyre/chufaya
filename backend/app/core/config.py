"""核心配置模块：基于 Pydantic Settings 统一管理环境变量。"""

from functools import lru_cache
from urllib.parse import quote_plus

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_INSECURE_DEFAULT_SECRETS = {
    "",
    "dev-access-secret-please-change-in-production-32b",
    "dev-refresh-secret-please-change-in-production-32b",
    "replace-with-strong-access-secret-key-at-least-32-chars",
    "replace-with-strong-refresh-secret-key-at-least-32-chars",
}
_INSECURE_DEFAULT_PASSWORDS = {
    "",
    "chufaya_dev_pass",
    "chufaya_root_pass",
    "chufaya_redis_pass",
    "chufaya_minio_pass",
}


class Settings(BaseSettings):
    """应用全局配置（自动从 .env 与系统环境变量读取）。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # 应用基础信息
    APP_NAME: str = "出发鸭 API"
    APP_ENV: str = "development"
    APP_DEBUG: bool = False
    APP_VERSION: str = "1.0.0"
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8080",
        "http://localhost",
        "https://localhost",
        "capacitor://localhost",
    ]

    # MySQL 8.0
    MYSQL_HOST: str = "127.0.0.1"
    MYSQL_PORT: int = 3306
    MYSQL_USER: str = "chufaya"
    MYSQL_PASSWORD: str = "chufaya_dev_pass"
    MYSQL_DATABASE: str = "chufaya"
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_ECHO: bool = False

    # Redis 7
    REDIS_HOST: str = "127.0.0.1"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: str = ""

    # JWT 双 Token 鉴权
    JWT_ACCESS_SECRET: str = "dev-access-secret-please-change-in-production-32b"
    JWT_REFRESH_SECRET: str = "dev-refresh-secret-please-change-in-production-32b"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_EXPIRE_MINUTES: int = 120
    JWT_REFRESH_EXPIRE_DAYS: int = 30

    # 对象存储（S3 / OSS / MinIO）
    S3_ENDPOINT_URL: str = "http://127.0.0.1:9000"
    S3_ACCESS_KEY: str = "chufaya_minio"
    S3_SECRET_KEY: str = "chufaya_minio_pass"
    S3_BUCKET: str = "chufaya-media"
    S3_REGION: str = "cn-east-1"
    S3_PUBLIC_BASE_URL: str = "http://127.0.0.1:9000/chufaya-media"
    S3_PRESIGN_EXPIRE_SECONDS: int = 900
    MAX_UPLOAD_IMAGE_BYTES: int = 10 * 1024 * 1024
    MAX_UPLOAD_AUDIO_BYTES: int = 20 * 1024 * 1024

    # 高德 Web Service API & Open-Meteo 实时天气源 & 和风天气（可选）
    AMAP_WEB_KEY: str = ""
    AMAP_API_BASE_URL: str = "https://restapi.amap.com/v3"
    OPEN_METEO_ENABLED: bool = True
    OPEN_METEO_BASE_URL: str = "https://api.open-meteo.com/v1/forecast"
    QWEATHER_API_KEY: str = ""
    QWEATHER_API_HOST: str = "https://devapi.qweather.com"

    # 大模型 AI 润色接口（OpenAI 兼容协议，支持 DeepSeek / 通义千问 / 智谱 / Kimi / OpenAI）
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = "https://api.deepseek.com/v1"
    LLM_MODEL: str = "deepseek-chat"
    LLM_TIMEOUT_SECONDS: float = 35.0

    # 云端语音转文字 ASR 接口（OpenAI Whisper 兼容协议，支持 SiliconFlow / Groq / OpenAI）
    ASR_API_KEY: str = ""
    ASR_BASE_URL: str = "https://api.siliconflow.cn/v1"
    ASR_MODEL: str = "FunAudioLLM/SenseVoiceSmall"

    # 应用端内自动检测更新与国内服务器 APK 代理缓存
    APP_UPDATE_GITHUB_REPO: str = "CalmGyre/chufaya"
    APP_UPDATE_CACHE_TTL_SECONDS: int = 300
    APP_UPDATE_APK_CACHE_DIR: str = "/tmp/chufaya_apk_cache"
    APP_UPDATE_MIRROR_PREFIXES: list[str] = [
        "https://gh-proxy.com/",
        "https://ghfast.top/",
    ]

    @field_validator("QWEATHER_API_HOST", mode="before")
    @classmethod
    def normalize_qweather_host(cls, value: str) -> str:
        raw = str(value or "").strip().rstrip("/")
        if not raw:
            return "https://devapi.qweather.com"
        if not raw.startswith(("http://", "https://")):
            return f"https://{raw}"
        return raw

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        origins: list[str]
        if isinstance(value, str) and not value.startswith("["):
            origins = [origin.strip() for origin in value.split(",") if origin.strip()]
        else:
            origins = list(value)  # type: ignore[arg-type]
        if any(origin == "*" for origin in origins):
            raise ValueError("CORS_ORIGINS 不允许使用通配符 '*'，请显式配置可信来源")
        return origins

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        """非开发/测试环境启动时强制拦截默认弱密钥、弱口令与 DEBUG 开启。"""
        if self.APP_ENV.lower() in {"development", "dev", "test", "testing"}:
            return self

        if self.APP_DEBUG:
            raise ValueError("生产环境严禁开启 APP_DEBUG=true")
        if (
            self.JWT_ACCESS_SECRET in _INSECURE_DEFAULT_SECRETS
            or len(self.JWT_ACCESS_SECRET) < 32
        ):
            raise ValueError("生产环境必须配置至少 32 位高强度 JWT_ACCESS_SECRET")
        if (
            self.JWT_REFRESH_SECRET in _INSECURE_DEFAULT_SECRETS
            or len(self.JWT_REFRESH_SECRET) < 32
        ):
            raise ValueError("生产环境必须配置至少 32 位高强度 JWT_REFRESH_SECRET")
        if self.JWT_ACCESS_SECRET == self.JWT_REFRESH_SECRET:
            raise ValueError("JWT_ACCESS_SECRET 与 JWT_REFRESH_SECRET 不能相同")
        if self.MYSQL_PASSWORD in _INSECURE_DEFAULT_PASSWORDS:
            raise ValueError("生产环境必须替换默认 MYSQL_PASSWORD")
        if self.REDIS_PASSWORD in _INSECURE_DEFAULT_PASSWORDS:
            raise ValueError("生产环境必须配置高强度 REDIS_PASSWORD")
        if self.S3_SECRET_KEY in _INSECURE_DEFAULT_PASSWORDS:
            raise ValueError("生产环境必须替换默认 S3_SECRET_KEY")
        return self

    @property
    def database_url(self) -> str:
        """构建 SQLAlchemy Async MySQL 连接串。"""
        user = quote_plus(self.MYSQL_USER)
        password = quote_plus(self.MYSQL_PASSWORD)
        return (
            f"mysql+aiomysql://{user}:{password}"
            f"@{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DATABASE}"
            "?charset=utf8mb4"
        )

    @property
    def redis_url(self) -> str:
        """构建 Redis 连接串。"""
        if self.REDIS_PASSWORD:
            password = quote_plus(self.REDIS_PASSWORD)
            return f"redis://:{password}@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
