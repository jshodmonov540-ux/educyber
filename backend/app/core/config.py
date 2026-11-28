from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from typing import Optional


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    APP_NAME: str = "Personal Cyber Academy API"
    APP_ENV: str = "development"
    SERVICE_ROLE: str = "api"  # "api", "ssh_gateway", "vm_worker", "docker_worker"
    APP_DEBUG: bool = True
    APP_SECRET_KEY: str = "default_insecure_secret_key_change_in_production_12345678"
    API_V1_PREFIX: str = "/api/v1"

    # CORS
    FRONTEND_URL: str = "http://localhost:3000"

    # Database
    POSTGRES_HOST: str = "127.0.0.1"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "cyberacademy"
    POSTGRES_USER: str = "cyberadmin"
    POSTGRES_PASSWORD: str = "cyberpassword_secure_dev_123"
    DATABASE_URL: Optional[str] = None

    @property
    def async_database_url(self) -> str:
        if self.DATABASE_URL:
            if self.DATABASE_URL.startswith("postgresql://"):
                return self.DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)
            return self.DATABASE_URL
        return f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"

    # Redis
    REDIS_HOST: str = "127.0.0.1"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: Optional[str] = None
    REDIS_URL: Optional[str] = None

    @property
    def resolved_redis_url(self) -> str:
        if self.REDIS_URL:
            return self.REDIS_URL
        auth_part = f":{self.REDIS_PASSWORD}@" if self.REDIS_PASSWORD else ""
        return f"redis://{auth_part}{self.REDIS_HOST}:{self.REDIS_PORT}/0"

    # Celery
    CELERY_BROKER_URL: Optional[str] = None
    CELERY_RESULT_BACKEND: Optional[str] = None

    @property
    def resolved_celery_broker_url(self) -> str:
        if self.CELERY_BROKER_URL:
            return self.CELERY_BROKER_URL
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/1"

    @property
    def resolved_celery_backend_url(self) -> str:
        if self.CELERY_RESULT_BACKEND:
            return self.CELERY_RESULT_BACKEND
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/2"

    # JWT & Security
    JWT_SECRET_KEY: str = "super_secret_jwt_key_personal_cyber_academy_2026_change_in_prod"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"

    # Initial Superuser Bootstrap
    FIRST_SUPERUSER_EMAIL: str = "admin@cyberacademy.uz"
    FIRST_SUPERUSER_PASSWORD: str = "AdminCyber2026!#Secure"
    FIRST_SUPERUSER_FULL_NAME: str = "Academy Master Admin"

    # Logging
    LOG_LEVEL: str = "INFO"

    # Phase 9: Advanced Labs Flag HMAC & Rotation
    FLAG_HMAC_SECRET: str = "pca-flag-hmac-secret-2026-change-in-production"
    FLAG_HMAC_PREVIOUS_SECRET: Optional[str] = None
    FLAG_RATE_LIMIT_MAX_PER_MIN: int = 10
    FLAG_RATE_LIMIT_WINDOW_SECONDS: int = 60

    # Phase 10: Monetization & Payment Providers
    PAYMENT_DEFAULT_CURRENCY: str = "UZS"
    PAYME_MERCHANT_ID: Optional[str] = None
    PAYME_SECRET_KEY: Optional[str] = None
    PAYME_SANDBOX: bool = True
    CLICK_SERVICE_ID: Optional[str] = None
    CLICK_MERCHANT_ID: Optional[str] = None
    CLICK_SECRET_KEY: Optional[str] = None
    CLICK_SANDBOX: bool = True
    REFERRAL_REWARD_TRIAL_DAYS: int = 2
    REQUIRE_SUBSCRIPTION_FOR_ADVANCED_LABS: bool = True

    # Docker Lab Engine
    DOCKER_MODE: str = "AUTO"  # "REAL_DOCKER", "SIMULATION", or "AUTO"
    ALLOW_DOCKER_SIMULATION: bool = True  # Allows safe simulation when Docker daemon is offline
    DOCKER_WORKER_SECRET: str = "internal-docker-worker-secret-pca-2026"

    # Phase 8: VM / SSH Infrastructure
    VM_MODE: str = "AUTO"  # "REAL_VM", "SIMULATION", or "AUTO"
    ALLOW_VM_SIMULATION: bool = True  # Allows simulation in dev/test only
    VM_PROVIDER_TYPE: str = "simulation"  # "proxmox", "kvm", or "simulation"
    PROXMOX_HOST: Optional[str] = None
    PROXMOX_PORT: int = 8006
    PROXMOX_USER: Optional[str] = None
    PROXMOX_TOKEN_NAME: Optional[str] = None
    PROXMOX_TOKEN_VALUE: Optional[str] = None
    PROXMOX_VERIFY_SSL: bool = True
    PROXMOX_DEFAULT_NODE: str = "pve"
    PROXMOX_DEFAULT_STORAGE: str = "local-lvm"
    PROXMOX_DEFAULT_BRIDGE: str = "vmbr1"
    KVM_URI: str = "qemu:///system"
    VM_WORKER_SECRET: str = "internal-vm-worker-secret-pca-2026"
    SSH_GATEWAY_HOST: str = "127.0.0.1"
    SSH_GATEWAY_PORT: int = 2222
    SSH_GATEWAY_SECRET: str = "ssh-gateway-internal-secret-pca-2026"
    SSH_GATEWAY_PRIVATE_KEY_PATH: Optional[str] = None
    ALLOWED_VM_SUBNETS: str = "10.200.0.0/16,10.201.0.0/16"
    ALLOWED_SSH_PORTS: str = "22"
    VM_TICKET_EXPIRE_SECONDS: int = 120
    WS_AUTH_TIMEOUT_SECONDS: float = 3.0
    MAX_VMS_PER_STUDENT: int = 2
    MAX_GLOBAL_CONCURRENT_VMS: int = 20
    MAX_WS_CONNECTIONS_PER_VM: int = 2
    MAX_PREAUTH_WS_PER_IP: int = 5
    VM_TICKET_RATE_LIMIT_PER_MIN: int = 15


settings = Settings()
