import enum
import hashlib
import hmac
import re
from typing import Literal, Union, Optional, Any
from pydantic import BaseModel, Field, field_validator, model_validator
from backend.app.core.config import settings


def compute_flag_hmac(value: str, key: str = settings.APP_SECRET_KEY) -> str:
    """Computes keyed HMAC-SHA256 for flag verification, eliminating offline rainbow-table brute force."""
    return hmac.new(key.encode("utf-8"), value.encode("utf-8"), hashlib.sha256).hexdigest()


def verify_flag_submission(submitted_value: str, flag: "FlagConfig", key: str = settings.APP_SECRET_KEY) -> bool:
    """Verifies a submitted flag against stored hash using constant-time comparison."""
    val = submitted_value.strip() if flag.normalize_whitespace else submitted_value
    if not flag.is_case_sensitive:
        val = val.lower()
    expected_hmac = compute_flag_hmac(val, key)
    raw_sha = hashlib.sha256(val.encode("utf-8")).hexdigest()
    if flag.flag_hash:
        return hmac.compare_digest(expected_hmac, flag.flag_hash) or hmac.compare_digest(raw_sha, flag.flag_hash)
    return False


class LabTypeEnum(str, enum.Enum):
    FILE_BASED = "file_based"
    DOCKER = "docker"
    VM = "vm"
    WEB = "web"
    NETWORK = "network"
    CTF = "ctf"


class LabDifficultyEnum(str, enum.Enum):
    BEGINNER = "beginner"
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"
    INSANE = "insane"


class LabCategoryEnum(str, enum.Enum):
    FORENSICS = "forensics"
    WEB_SECURITY = "web_security"
    NETWORK_SECURITY = "network_security"
    REVERSE_ENGINEERING = "reverse_engineering"
    CRYPTOGRAPHY = "cryptography"
    BINARY_EXPLOITATION = "binary_exploitation"
    CLOUD_SECURITY = "cloud_security"
    GENERAL = "general"


class ValidationModeEnum(str, enum.Enum):
    FLAG = "flag"
    AUTOMATIC = "automatic"
    MANUAL = "manual"


class AccessVisibilityEnum(str, enum.Enum):
    PUBLIC = "public"
    ENROLLED_ONLY = "enrolled_only"
    PRIVATE = "private"


class GradingModeEnum(str, enum.Enum):
    AUTOMATIC = "automatic"
    FLAG = "flag"
    RUBRIC = "rubric"


class NetworkAccessEnum(str, enum.Enum):
    NONE = "none"
    ISOLATED = "isolated"
    INTERNAL = "internal"
    INTERNET_RESTRICTED = "internet_restricted"


# -------------------------------------------------------------
# Base Lab Meta
# -------------------------------------------------------------
class LabMetaConfig(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    slug: str = Field(..., min_length=3, max_length=120)
    description: str = Field(..., min_length=5)
    category: LabCategoryEnum = Field(default=LabCategoryEnum.GENERAL)
    lab_type: LabTypeEnum = Field(...)
    difficulty: LabDifficultyEnum = Field(default=LabDifficultyEnum.EASY)
    estimated_minutes: int = Field(default=45, ge=1, le=1440)

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, v: str) -> str:
        if not re.match(r"^[a-z0-9]+(?:[a-z0-9_-]*[a-z0-9]+)?$", v):
            raise ValueError("Slug faqat kichik harflar, raqamlar, defis va tagchiziqdan iborat bo'lishi kerak")
        return v


# -------------------------------------------------------------
# Type-Specific Environment Schemas (Declarative Configuration)
# -------------------------------------------------------------
class LabFileItem(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str = Field(default="")
    size_mb: float = Field(default=1.0, ge=0.001, le=500.0)
    mime_type: str = Field(default="application/octet-stream")
    download_url: Optional[str] = None
    allow_download: bool = True
    sha256: Optional[str] = None

    @field_validator("name")
    @classmethod
    def validate_safe_filename(cls, v: str) -> str:
        if ".." in v or "/" in v or "\\" in v:
            raise ValueError("Fayl nomida katalog ajratuvchi yoki xavfli belgilar bo'lmasligi kerak")
        return v


class FileBasedEnvironmentConfig(BaseModel):
    type: Literal["file_based"] = "file_based"
    files: list[LabFileItem] = Field(default_factory=list)


class DockerEnvironmentConfig(BaseModel):
    type: Literal["docker"] = "docker"
    image: str = Field(..., min_length=3, max_length=255)
    container_name: Optional[str] = None
    exposed_ports: list[int] = Field(default_factory=list)
    environment_variables: dict[str, str] = Field(default_factory=dict)
    startup_command: Optional[str] = None
    timeout_minutes: int = Field(default=60, ge=5, le=480)
    cleanup_policy: str = Field(default="delete_on_stop")

    @field_validator("image")
    @classmethod
    def validate_image_name(cls, v: str) -> str:
        # Strict Docker image reference validation
        # Pattern: [registry/][namespace/]repository[:tag][@digest]
        pattern = r"^(?:(?:[a-zA-Z0-9.-]+(?::[0-9]+)?\/)?[a-z0-9]+(?:[._-][a-z0-9]+)*(?:\/[a-z0-9]+(?:[._-][a-z0-9]+)*)*)(?::[a-zA-Z0-9_.-]+)?(?:@[a-zA-Z0-9]+:[a-fA-F0-9]+)?$"
        if not re.match(pattern, v):
            raise ValueError(f"Container image formati noto'g'ri (Docker spec ga mos emas): '{v}'")

        dangerous_patterns = [
            ";", "&&", "|", "`", "$", "\n", "\r", "--privileged", "--net",
            "-v", "/var/run/docker.sock", "file://", "../", ".."
        ]
        for dp in dangerous_patterns:
            if dp in v.lower():
                raise ValueError(f"Container image nomida xavfli yoki ruxsat etilmagan element aniqlandi: '{dp}'")
        return v

    @field_validator("exposed_ports")
    @classmethod
    def validate_ports(cls, ports: list[int]) -> list[int]:
        for p in ports:
            if not (1 <= p <= 65535):
                raise ValueError(f"Port 1 va 65535 oralig'ida bo'lishi kerak: {p}")
        return ports


class VMEnvironmentConfig(BaseModel):
    type: Literal["vm"] = "vm"
    template_ref: str = Field(..., min_length=3, max_length=120)
    os: str = Field(default="Ubuntu 22.04 LTS")
    cpu_cores: int = Field(default=2, ge=1, le=8)
    ram_mb: int = Field(default=4096, ge=1024, le=32768)
    disk_gb: int = Field(default=20, ge=5, le=100)
    network_profile: str = Field(default="isolated")
    access_method: str = Field(default="web_terminal")
    startup_script: Optional[str] = None
    timeout_minutes: int = Field(default=90, ge=10, le=480)
    snapshot_policy: str = Field(default="reset_on_stop")

    @field_validator("startup_script")
    @classmethod
    def validate_script(cls, v: Optional[str]) -> Optional[str]:
        if v and len(v) > 10000:
            raise ValueError("Startup script maksimal 10,000 belgidan oshmasligi kerak")
        return v


class WebEnvironmentConfig(BaseModel):
    type: Literal["web"] = "web"
    target_name: str = Field(default="Vulnerable Web App", max_length=255)
    vulnerabilities: list[str] = Field(default_factory=list)
    attack_vectors: list[str] = Field(default_factory=list)
    scope: list[str] = Field(default_factory=list)
    internal_port: int = Field(default=80, ge=1, le=65535)
    instructions: Optional[str] = None


class NetworkHostConfig(BaseModel):
    hostname: str = Field(..., min_length=1, max_length=100)
    ip: str = Field(..., min_length=7, max_length=45)
    os: str = Field(default="Linux")
    role: str = Field(default="server")
    services: list[str] = Field(default_factory=list)


class NetworkServiceConfig(BaseModel):
    port: int = Field(..., ge=1, le=65535)
    protocol: str = Field(default="tcp")
    service_name: str = Field(..., min_length=1, max_length=50)


class NetworkEnvironmentConfig(BaseModel):
    type: Literal["network"] = "network"
    topology_type: str = Field(default="lan_dmz")
    diagram_url: Optional[str] = None
    hosts: list[NetworkHostConfig] = Field(default_factory=list)
    services: list[NetworkServiceConfig] = Field(default_factory=list)
    traffic_files: list[str] = Field(default_factory=list)


class CTFEnvironmentConfig(BaseModel):
    type: Literal["ctf"] = "ctf"
    format: str = Field(default="jeopardy")
    challenge_categories: list[str] = Field(
        default_factory=lambda: ["web", "crypto", "forensics", "reverse", "pwn", "misc"]
    )
    dynamic_scoring: bool = Field(default=False)
    decay_limit: Optional[int] = Field(default=10, ge=1)
    minimum_points: Optional[int] = Field(default=50, ge=10)


EnvironmentUnion = Union[
    FileBasedEnvironmentConfig,
    DockerEnvironmentConfig,
    VMEnvironmentConfig,
    WebEnvironmentConfig,
    NetworkEnvironmentConfig,
    CTFEnvironmentConfig
]


# -------------------------------------------------------------
# Resources Limits Schema
# -------------------------------------------------------------
class ResourcesConfig(BaseModel):
    cpu: float = Field(default=1.0, ge=0.25, le=16.0)
    memory_mb: int = Field(default=1024, ge=128, le=32768)
    storage_mb: int = Field(default=2048, ge=256, le=102400)
    timeout_minutes: int = Field(default=60, ge=5, le=480)
    max_attempts: int = Field(default=10, ge=1, le=100)
    network_access: NetworkAccessEnum = Field(default=NetworkAccessEnum.ISOLATED)


# -------------------------------------------------------------
# Hints & Flags
# -------------------------------------------------------------
class HintConfig(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    text: str = Field(..., min_length=1)
    cost_points: int = Field(default=0, ge=0, le=1000)
    penalty_percent: int = Field(default=0, ge=0, le=100)


class FlagConfig(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    task_id: Optional[str] = None
    flag_value: Optional[str] = None  # Sensitive secret!
    flag_hash: Optional[str] = None
    is_case_sensitive: bool = True
    normalize_whitespace: bool = True
    points: int = Field(default=100, ge=0, le=10000)
    max_attempts: int = Field(default=10, ge=1, le=100)

    @model_validator(mode="after")
    def compute_flag_hash(self) -> "FlagConfig":
        if self.flag_value and not self.flag_hash:
            val = self.flag_value.strip() if self.normalize_whitespace else self.flag_value
            if not self.is_case_sensitive:
                val = val.lower()
            self.flag_hash = compute_flag_hmac(val)
        return self


# -------------------------------------------------------------
# Tasks
# -------------------------------------------------------------
class TaskConfig(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    title: str = Field(..., min_length=2, max_length=255)
    description: str = Field(default="")
    instructions: str = Field(default="")
    points: int = Field(default=100, ge=0, le=5000)
    difficulty: LabDifficultyEnum = Field(default=LabDifficultyEnum.EASY)
    order: int = Field(default=1, ge=0)
    time_limit_minutes: Optional[int] = Field(default=None, ge=1, le=480)
    hints: list[HintConfig] = Field(default_factory=list)
    flags: list[FlagConfig] = Field(default_factory=list)

    @field_validator("id")
    @classmethod
    def validate_task_id(cls, v: str) -> str:
        if not re.match(r"^[a-zA-Z0-9_-]+$", v):
            raise ValueError("Task ID faqat harf, raqam, tire va tagchiziqdan iborat bo'lishi kerak")
        return v


# -------------------------------------------------------------
# Validation, Access, Grading
# -------------------------------------------------------------
class ValidationConfig(BaseModel):
    mode: ValidationModeEnum = Field(default=ValidationModeEnum.FLAG)
    global_flags: list[FlagConfig] = Field(default_factory=list)


class AccessConfig(BaseModel):
    visibility: AccessVisibilityEnum = Field(default=AccessVisibilityEnum.PRIVATE)
    requires_enrollment: bool = Field(default=False)


class GradingConfig(BaseModel):
    mode: GradingModeEnum = Field(default=GradingModeEnum.AUTOMATIC)
    passing_score: int = Field(default=70, ge=0, le=100)


# -------------------------------------------------------------
# Canonical Lab Configuration Schema (Version 1.0)
# -------------------------------------------------------------
class CanonicalLabConfig(BaseModel):
    schema_version: str = Field(default="1.0")
    lab: LabMetaConfig
    environment: dict[str, Any]
    resources: ResourcesConfig = Field(default_factory=ResourcesConfig)
    tasks: list[TaskConfig] = Field(default_factory=list)
    validation: ValidationConfig = Field(default_factory=ValidationConfig)
    access: AccessConfig = Field(default_factory=AccessConfig)
    grading: GradingConfig = Field(default_factory=GradingConfig)

    @model_validator(mode="after")
    def validate_type_and_integrity(self) -> "CanonicalLabConfig":
        # 1. Verify schema_version
        if self.schema_version != "1.0":
            raise ValueError(f"Noma'lum schema_version: {self.schema_version}. Faqat '1.0' qo'llab-quvvatlanadi")

        # 2. Verify environment.type matches lab.lab_type
        lab_type_val = self.lab.lab_type.value
        env_type = self.environment.get("type")
        if env_type != lab_type_val:
            raise ValueError(
                f"Environment turi ('{env_type}') laboratoriya turiga ('{lab_type_val}') mos kelmadi"
            )

        # 3. Validate environment through type-specific schema
        if lab_type_val == LabTypeEnum.FILE_BASED.value:
            FileBasedEnvironmentConfig.model_validate(self.environment)
        elif lab_type_val == LabTypeEnum.DOCKER.value:
            DockerEnvironmentConfig.model_validate(self.environment)
        elif lab_type_val == LabTypeEnum.VM.value:
            VMEnvironmentConfig.model_validate(self.environment)
        elif lab_type_val == LabTypeEnum.WEB.value:
            WebEnvironmentConfig.model_validate(self.environment)
        elif lab_type_val == LabTypeEnum.NETWORK.value:
            NetworkEnvironmentConfig.model_validate(self.environment)
        elif lab_type_val == LabTypeEnum.CTF.value:
            CTFEnvironmentConfig.model_validate(self.environment)

        # 4. Validate unique task IDs
        task_ids = [t.id for t in self.tasks]
        if len(task_ids) != len(set(task_ids)):
            raise ValueError("Vazifalar (Tasks) ID takrorlanmas (unique) bo'lishi shart")

        # 5. Validate unique flag IDs across all tasks and global flags
        all_flag_ids = [f.id for f in self.validation.global_flags]
        for t in self.tasks:
            all_flag_ids.extend([f.id for f in t.flags])
        if len(all_flag_ids) != len(set(all_flag_ids)):
            raise ValueError("Barcha flag ID takrorlanmas (unique) bo'lishi shart")

        return self
