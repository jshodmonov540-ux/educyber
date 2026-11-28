import copy
import json
import uuid
import yaml
from typing import Optional, Any
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.lab import Lab, LabStatus, LabTemplate, LabVersion, LabAuditLog, LabType
from backend.app.models.user import User, UserRole
from backend.app.repositories.lab_repo import LabRepository
from backend.app.schemas.lab_config import CanonicalLabConfig


def construct_mapping_unique(loader, node, deep=False):
    mapping = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in mapping:
            raise ValueError(f"YAML dublikat kalit aniqlandi: '{key}'. Bir xil kalitni takrorlash taqiqlanadi")
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


class SafeLabYamlLoader(yaml.SafeLoader):
    alias_count = 0
    MAX_ALIASES = 5

    def compose_node(self, parent, index):
        if self.check_event(yaml.events.AliasEvent):
            self.alias_count += 1
            if self.alias_count > self.MAX_ALIASES:
                raise ValueError("YAML xavfsizlik cheklovi: ortiqcha alias yoki anchorlardan foydalanish taqiqlanadi (Billion Laughs himoyasi)")
        return super().compose_node(parent, index)


SafeLabYamlLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    construct_mapping_unique
)


class LabService:

    # -------------------------------------------------------------
    # Safe YAML & JSON Utilities
    # -------------------------------------------------------------
    @staticmethod
    def parse_yaml_safely(yaml_str: str) -> dict[str, Any]:
        """Safely parses YAML without code execution, limiting size, aliases and nesting depth, rejecting duplicate keys."""
        if len(yaml_str.encode("utf-8")) > 512 * 1024:  # 512 KB
            raise ValueError("Konfiguratsiya fayli hajmi 512 KB dan oshmasligi kerak")

        try:
            loader = SafeLabYamlLoader(yaml_str)
            try:
                parsed = loader.get_single_data()
            finally:
                loader.dispose()
        except ValueError as ve:
            raise ve
        except Exception as e:
            raise ValueError(f"YAML sintaksis xatosi: {str(e)}")

        if not isinstance(parsed, dict):
            raise ValueError("YAML ildiz elementi lug'at (dictionary/object) bo'lishi shart")

        def check_depth(d: Any, depth: int = 0) -> None:
            if depth > 15:
                raise ValueError("Konfiguratsiyaning ichma-ich joylashuv (nesting) chuqurligi juda katta (>15)")
            if isinstance(d, dict):
                for v in d.values():
                    check_depth(v, depth + 1)
            elif isinstance(d, list):
                for item in d:
                    check_depth(item, depth + 1)

        check_depth(parsed)
        return parsed

    @staticmethod
    def dump_yaml_clean(data: dict[str, Any]) -> str:
        return yaml.dump(data, sort_keys=False, default_flow_style=False, allow_unicode=True)

    @staticmethod
    def mask_secrets(config: dict[str, Any], reveal_flags: bool = False, mask_hash: bool = False) -> dict[str, Any]:
        """Masks plaintext flags and optionally hashes for non-owners or student-facing representations."""
        cfg = copy.deepcopy(config)
        if reveal_flags:
            return cfg

        # Mask task flags
        for task in cfg.get("tasks", []):
            for flag in task.get("flags", []):
                flag["flag_value"] = None
                if mask_hash:
                    flag["flag_hash"] = None

        # Mask global flags
        for flag in cfg.get("validation", {}).get("global_flags", []):
            flag["flag_value"] = None
            if mask_hash:
                flag["flag_hash"] = None

        return cfg

    @staticmethod
    def validate_canonical_config(data: dict[str, Any]) -> tuple[bool, Optional[CanonicalLabConfig], list[str]]:
        try:
            validated = CanonicalLabConfig.model_validate(data)
            return True, validated, []
        except Exception as e:
            errors = []
            if hasattr(e, "errors"):
                for err in e.errors():
                    loc = " -> ".join(str(l) for l in err.get("loc", []))
                    msg = err.get("msg", "")
                    errors.append(f"{loc}: {msg}" if loc else msg)
            else:
                errors.append(str(e))
            return False, None, errors

    # -------------------------------------------------------------
    # Authorization & Ownership
    # -------------------------------------------------------------
    @staticmethod
    def _verify_lab_ownership_or_admin(lab: Lab, user: User) -> None:
        if user.role == UserRole.ADMIN:
            return
        if user.role == UserRole.INSTRUCTOR and lab.created_by == user.id:
            return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Siz faqat o'zingiz yaratgan laboratoriyalarni boshqara olasiz"
        )

    # -------------------------------------------------------------
    # Lab CRUD & Lifecycle
    # -------------------------------------------------------------
    @classmethod
    async def create_lab(
        cls,
        db: AsyncSession,
        config: dict[str, Any],
        user: User,
        ip_address: Optional[str] = None
    ) -> Lab:
        is_valid, validated_obj, errors = cls.validate_canonical_config(config)
        if not is_valid or not validated_obj:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Konfiguratsiya xatosi: {'; '.join(errors)}"
            )

        # Check slug uniqueness
        existing = await LabRepository.get_by_slug(db, validated_obj.lab.slug)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Bunday slug ('{validated_obj.lab.slug}') bilan laboratoriya allaqachon mavjud"
            )

        clean_config = validated_obj.model_dump()
        total_points = sum(t.get("points", 0) for t in clean_config.get("tasks", []))
        if total_points == 0:
            total_points = 100

        lab = Lab(
            title=validated_obj.lab.title,
            slug=validated_obj.lab.slug,
            description=validated_obj.lab.description,
            lab_type=validated_obj.lab.lab_type.value,
            difficulty=validated_obj.lab.difficulty.value,
            category=validated_obj.lab.category.value,
            estimated_time_minutes=validated_obj.lab.estimated_minutes,
            points=total_points,
            is_published=False,
            status=LabStatus.DRAFT.value,
            is_archived=False,
            version=1,
            config=clean_config,
            created_by=user.id
        )
        created_lab = await LabRepository.create_lab(db, lab)

        # Create version 1
        version = LabVersion(
            lab_id=created_lab.id,
            version=1,
            title=created_lab.title,
            config=clean_config,
            changelog="Boshlang'ich versiya yaratildi",
            created_by=user.id
        )
        await LabRepository.create_version(db, version)

        # Audit log
        audit = LabAuditLog(
            lab_id=created_lab.id,
            user_id=user.id,
            action="created",
            details={"title": created_lab.title, "lab_type": created_lab.lab_type},
            ip_address=ip_address
        )
        await LabRepository.create_audit_log(db, audit)

        return created_lab

    @classmethod
    async def update_lab(
        cls,
        db: AsyncSession,
        lab_id: uuid.UUID,
        config: dict[str, Any],
        user: User,
        changelog: Optional[str] = None,
        ip_address: Optional[str] = None
    ) -> Lab:
        lab = await LabRepository.get_by_id(db, lab_id)
        if not lab:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Laboratoriya topilmadi")

        cls._verify_lab_ownership_or_admin(lab, user)

        is_valid, validated_obj, errors = cls.validate_canonical_config(config)
        if not is_valid or not validated_obj:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Konfiguratsiya xatosi: {'; '.join(errors)}"
            )

        # If slug changed, verify uniqueness
        if validated_obj.lab.slug != lab.slug:
            existing = await LabRepository.get_by_slug(db, validated_obj.lab.slug)
            if existing and existing.id != lab.id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Bunday slug ('{validated_obj.lab.slug}') bilan boshqa laboratoriya mavjud"
                )
            lab.slug = validated_obj.lab.slug

        clean_config = validated_obj.model_dump()
        total_points = sum(t.get("points", 0) for t in clean_config.get("tasks", []))
        if total_points == 0:
            total_points = 100

        lab.title = validated_obj.lab.title
        lab.description = validated_obj.lab.description
        lab.lab_type = validated_obj.lab.lab_type.value
        lab.difficulty = validated_obj.lab.difficulty.value
        lab.category = validated_obj.lab.category.value
        lab.estimated_time_minutes = validated_obj.lab.estimated_minutes
        lab.points = total_points
        lab.config = clean_config
        lab.version += 1

        updated_lab = await LabRepository.update_lab(db, lab)

        # Create new version snapshot
        version = LabVersion(
            lab_id=updated_lab.id,
            version=updated_lab.version,
            title=updated_lab.title,
            config=clean_config,
            changelog=changelog or f"Versiya {updated_lab.version} yangilandi",
            created_by=user.id
        )
        await LabRepository.create_version(db, version)

        # Audit log
        audit = LabAuditLog(
            lab_id=updated_lab.id,
            user_id=user.id,
            action="updated",
            details={"version": updated_lab.version, "changelog": changelog},
            ip_address=ip_address
        )
        await LabRepository.create_audit_log(db, audit)

        return updated_lab

    @classmethod
    async def publish_lab(
        cls,
        db: AsyncSession,
        lab_id: uuid.UUID,
        user: User,
        ip_address: Optional[str] = None
    ) -> Lab:
        lab = await LabRepository.get_by_id(db, lab_id)
        if not lab:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Laboratoriya topilmadi")

        cls._verify_lab_ownership_or_admin(lab, user)

        # Strict validation before publish
        is_valid, validated_obj, errors = cls.validate_canonical_config(lab.config)
        if not is_valid or not validated_obj:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Laboratoriyani e'lon qilib bo'lmaydi. Xatolar: {'; '.join(errors)}"
            )

        if not validated_obj.tasks:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Laboratoriyani e'lon qilish uchun kamida bitta vazifa (task) bo'lishi shart"
            )

        lab.status = LabStatus.PUBLISHED.value
        lab.is_published = True
        lab.is_archived = False
        updated = await LabRepository.update_lab(db, lab)

        audit = LabAuditLog(
            lab_id=updated.id,
            user_id=user.id,
            action="published",
            details={"status": lab.status},
            ip_address=ip_address
        )
        await LabRepository.create_audit_log(db, audit)
        return updated

    @classmethod
    async def unpublish_lab(
        cls,
        db: AsyncSession,
        lab_id: uuid.UUID,
        user: User,
        ip_address: Optional[str] = None
    ) -> Lab:
        lab = await LabRepository.get_by_id(db, lab_id)
        if not lab:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Laboratoriya topilmadi")

        cls._verify_lab_ownership_or_admin(lab, user)

        lab.status = LabStatus.UNPUBLISHED.value
        lab.is_published = False
        updated = await LabRepository.update_lab(db, lab)

        audit = LabAuditLog(
            lab_id=updated.id,
            user_id=user.id,
            action="unpublished",
            details={"status": lab.status},
            ip_address=ip_address
        )
        await LabRepository.create_audit_log(db, audit)
        return updated

    @classmethod
    async def archive_lab(
        cls,
        db: AsyncSession,
        lab_id: uuid.UUID,
        user: User,
        ip_address: Optional[str] = None
    ) -> Lab:
        lab = await LabRepository.get_by_id(db, lab_id)
        if not lab:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Laboratoriya topilmadi")

        cls._verify_lab_ownership_or_admin(lab, user)

        lab.status = LabStatus.ARCHIVED.value
        lab.is_archived = True
        lab.is_published = False
        updated = await LabRepository.update_lab(db, lab)

        audit = LabAuditLog(
            lab_id=updated.id,
            user_id=user.id,
            action="archived",
            details={"is_archived": True},
            ip_address=ip_address
        )
        await LabRepository.create_audit_log(db, audit)
        return updated

    # -------------------------------------------------------------
    # Templates Management
    # -------------------------------------------------------------
    @classmethod
    async def seed_system_templates(cls, db: AsyncSession) -> None:
        """Seeds initial system templates for all 6 lab types if not already present."""
        templates_data = [
            {
                "title": "Log Tahlili (File-based Lab)",
                "slug": "template-file-log-analysis",
                "description": "Linux server tizimi va autentifikatsiya loglarini tahlil qilish shabloni",
                "lab_type": "file_based",
                "difficulty": "beginner",
                "category": "forensics",
                "is_system": True,
                "config": {
                    "schema_version": "1.0",
                    "lab": {
                        "title": "Linux Log Tahlili",
                        "slug": "linux-log-analysis",
                        "description": "Linux server autentifikatsiya log fayllarini tahlil qiling.",
                        "category": "forensics",
                        "lab_type": "file_based",
                        "difficulty": "beginner",
                        "estimated_minutes": 45
                    },
                    "environment": {
                        "type": "file_based",
                        "files": [
                            {
                                "name": "auth.log",
                                "description": "Server autentifikatsiya logi",
                                "size_mb": 1.5,
                                "mime_type": "text/plain",
                                "allow_download": True
                            }
                        ]
                    },
                    "resources": {
                        "cpu": 1.0,
                        "memory_mb": 512,
                        "storage_mb": 1024,
                        "timeout_minutes": 60,
                        "max_attempts": 10,
                        "network_access": "none"
                    },
                    "tasks": [
                        {
                            "id": "task-1",
                            "title": "Shubhali IP manzilni aniqlang",
                            "description": "Muvaffaqiyatsiz login urinishlari amalga oshirilgan IP manzilni toping.",
                            "instructions": "auth.log faylini tahlil qiling va eng ko'p xato urinishlar qilgan IP manzilni kiriting.",
                            "points": 100,
                            "difficulty": "easy",
                            "order": 1,
                            "hints": [
                                {"id": "hint-1", "text": "grep 'Failed password' auth.log buyrug'idan foydalaning", "cost_points": 10, "penalty_percent": 10}
                            ],
                            "flags": [
                                {
                                    "id": "flag-1",
                                    "flag_value": "FLAG{192.168.1.105}",
                                    "is_case_sensitive": True,
                                    "normalize_whitespace": True,
                                    "points": 100,
                                    "max_attempts": 10
                                }
                            ]
                        }
                    ],
                    "validation": {"mode": "flag", "global_flags": []},
                    "access": {"visibility": "public", "requires_enrollment": False},
                    "grading": {"mode": "automatic", "passing_score": 70}
                }
            },
            {
                "title": "Zaif Linux Konteyneri (Docker Lab)",
                "slug": "template-docker-vulnerable-container",
                "description": "Docker konteyneridagi zaif xizmatni o'rganish va eksploit qilish shabloni",
                "lab_type": "docker",
                "difficulty": "medium",
                "category": "general",
                "is_system": True,
                "config": {
                    "schema_version": "1.0",
                    "lab": {
                        "title": "Zaif Linux Konteyneri",
                        "slug": "vulnerable-linux-container",
                        "description": "Docker muhitida xavfsizlik kamchiliklarini tekshirish.",
                        "category": "general",
                        "lab_type": "docker",
                        "difficulty": "medium",
                        "estimated_minutes": 60
                    },
                    "environment": {
                        "type": "docker",
                        "image": "cyberacademy/soc-lab:1.0",
                        "container_name": "soc-container",
                        "exposed_ports": [80, 22],
                        "environment_variables": {"SEC_ENV": "training"},
                        "startup_command": None,
                        "timeout_minutes": 60,
                        "cleanup_policy": "delete_on_stop"
                    },
                    "resources": {
                        "cpu": 1.0,
                        "memory_mb": 1024,
                        "storage_mb": 2048,
                        "timeout_minutes": 60,
                        "max_attempts": 10,
                        "network_access": "isolated"
                    },
                    "tasks": [
                        {
                            "id": "task-1",
                            "title": "Ochiq portlarni aniqlang",
                            "description": "Nmap yordamida ochiq xizmatlarni skaner qiling.",
                            "instructions": "Serverdagi ochiq HTTP xizmat versiyasini aniqlang.",
                            "points": 100,
                            "difficulty": "easy",
                            "order": 1,
                            "hints": [],
                            "flags": [
                                {
                                    "id": "flag-1",
                                    "flag_value": "FLAG{apache_2.4.41}",
                                    "is_case_sensitive": False,
                                    "normalize_whitespace": True,
                                    "points": 100,
                                    "max_attempts": 5
                                }
                            ]
                        }
                    ],
                    "validation": {"mode": "flag", "global_flags": []},
                    "access": {"visibility": "public", "requires_enrollment": False},
                    "grading": {"mode": "automatic", "passing_score": 70}
                }
            },
            {
                "title": "Virtual Mashina Muhiti (VM Lab)",
                "slug": "template-vm-ubuntu-environment",
                "description": "Ubuntu 22.04 LTS to'liq virtual mashina amaliyoti shabloni",
                "lab_type": "vm",
                "difficulty": "medium",
                "category": "general",
                "is_system": True,
                "config": {
                    "schema_version": "1.0",
                    "lab": {
                        "title": "Ubuntu VM Amaliyoti",
                        "slug": "ubuntu-vm-environment",
                        "description": "To'liq operatsion tizim muhitida tizim administratsiyasi va audit.",
                        "category": "general",
                        "lab_type": "vm",
                        "difficulty": "medium",
                        "estimated_minutes": 90
                    },
                    "environment": {
                        "type": "vm",
                        "template_ref": "ubuntu-22.04-soc-base",
                        "os": "Ubuntu 22.04 LTS",
                        "cpu_cores": 2,
                        "ram_mb": 4096,
                        "disk_gb": 20,
                        "network_profile": "isolated",
                        "access_method": "web_terminal",
                        "startup_script": None,
                        "timeout_minutes": 90,
                        "snapshot_policy": "reset_on_stop"
                    },
                    "resources": {
                        "cpu": 2.0,
                        "memory_mb": 4096,
                        "storage_mb": 20480,
                        "timeout_minutes": 90,
                        "max_attempts": 5,
                        "network_access": "isolated"
                    },
                    "tasks": [
                        {
                            "id": "task-1",
                            "title": "Root ruxsatini tahlil qiling",
                            "description": "Sudoers konfiguratsiyasidagi zaiflikni toping.",
                            "instructions": "NOPASSWD huquqiga ega bo'lgan foydalanuvchini toping.",
                            "points": 150,
                            "difficulty": "medium",
                            "order": 1,
                            "hints": [],
                            "flags": [
                                {
                                    "id": "flag-1",
                                    "flag_value": "FLAG{sudoers_misconfig_found}",
                                    "is_case_sensitive": True,
                                    "normalize_whitespace": True,
                                    "points": 150,
                                    "max_attempts": 10
                                }
                            ]
                        }
                    ],
                    "validation": {"mode": "flag", "global_flags": []},
                    "access": {"visibility": "private", "requires_enrollment": False},
                    "grading": {"mode": "automatic", "passing_score": 75}
                }
            },
            {
                "title": "Veb Zaifliklar Tahlili (Web Lab)",
                "slug": "template-web-owasp-top10",
                "description": "SQL Injection, XSS va CSRF veb xavfsizlik mashg'ulotlari shabloni",
                "lab_type": "web",
                "difficulty": "easy",
                "category": "web_security",
                "is_system": True,
                "config": {
                    "schema_version": "1.0",
                    "lab": {
                        "title": "OWASP Veb Zaifliklar",
                        "slug": "owasp-web-vulnerabilities",
                        "description": "Veb ilovalardagi eng keng tarqalgan kamchiliklarni o'rganing.",
                        "category": "web_security",
                        "lab_type": "web",
                        "difficulty": "easy",
                        "estimated_minutes": 60
                    },
                    "environment": {
                        "type": "web",
                        "target_name": "Juice Shop Demo",
                        "vulnerabilities": ["SQLi", "XSS", "IDOR"],
                        "attack_vectors": ["/api/login", "/search"],
                        "scope": ["http://localhost:3000"],
                        "internal_port": 3000,
                        "instructions": "Veb brauzer yoki Burp Suite orqali tekshiring."
                    },
                    "resources": {
                        "cpu": 1.0,
                        "memory_mb": 1024,
                        "storage_mb": 2048,
                        "timeout_minutes": 60,
                        "max_attempts": 10,
                        "network_access": "internal"
                    },
                    "tasks": [
                        {
                            "id": "task-1",
                            "title": "SQL Injection orqali autentifikatsiyani chetlab o'ting",
                            "description": "' OR 1=1 -- payloadidan foydalanib admin hisobiga kiring.",
                            "instructions": "Admin paneliga kirish uchun login maydoniga SQL injection kiriting.",
                            "points": 100,
                            "difficulty": "easy",
                            "order": 1,
                            "hints": [],
                            "flags": [
                                {
                                    "id": "flag-1",
                                    "flag_value": "FLAG{sqli_bypass_success}",
                                    "is_case_sensitive": True,
                                    "normalize_whitespace": True,
                                    "points": 100,
                                    "max_attempts": 10
                                }
                            ]
                        }
                    ],
                    "validation": {"mode": "flag", "global_flags": []},
                    "access": {"visibility": "public", "requires_enrollment": False},
                    "grading": {"mode": "automatic", "passing_score": 70}
                }
            },
            {
                "title": "Tarmoq Topologiyasi va Trafik (Network Lab)",
                "slug": "template-network-topology-triage",
                "description": "LAN/DMZ topologiyasi va Wireshark PCAP tahlili shabloni",
                "lab_type": "network",
                "difficulty": "medium",
                "category": "network_security",
                "is_system": True,
                "config": {
                    "schema_version": "1.0",
                    "lab": {
                        "title": "Tarmoq Trafiki Tahlili",
                        "slug": "network-traffic-triage",
                        "description": "Tarmoq paketlari va xavfsizlik devorlari loglarini tahlil qiling.",
                        "category": "network_security",
                        "lab_type": "network",
                        "difficulty": "medium",
                        "estimated_minutes": 75
                    },
                    "environment": {
                        "type": "network",
                        "topology_type": "lan_dmz",
                        "diagram_url": None,
                        "hosts": [
                            {"hostname": "router-01", "ip": "192.168.1.1", "os": "VyOS", "role": "gateway", "services": ["ssh", "dns"]},
                            {"hostname": "web-srv", "ip": "192.168.1.10", "os": "Ubuntu", "role": "server", "services": ["http", "https"]}
                        ],
                        "services": [
                            {"port": 80, "protocol": "tcp", "service_name": "http"},
                            {"port": 53, "protocol": "udp", "service_name": "dns"}
                        ],
                        "traffic_files": ["capture-01.pcap"]
                    },
                    "resources": {
                        "cpu": 1.0,
                        "memory_mb": 1024,
                        "storage_mb": 2048,
                        "timeout_minutes": 75,
                        "max_attempts": 10,
                        "network_access": "isolated"
                    },
                    "tasks": [
                        {
                            "id": "task-1",
                            "title": "DNS so'rovlaridagi anomaliyani aniqlang",
                            "description": "DNS tunnelling yoki shubhali domenni toping.",
                            "instructions": "PCAP faylidagi g'ayritabiiy uzunlikdagi TXT so'rovlarini tahlil qiling.",
                            "points": 120,
                            "difficulty": "medium",
                            "order": 1,
                            "hints": [],
                            "flags": [
                                {
                                    "id": "flag-1",
                                    "flag_value": "FLAG{dns_tunneling_detected_xyz}",
                                    "is_case_sensitive": True,
                                    "normalize_whitespace": True,
                                    "points": 120,
                                    "max_attempts": 10
                                }
                            ]
                        }
                    ],
                    "validation": {"mode": "flag", "global_flags": []},
                    "access": {"visibility": "public", "requires_enrollment": False},
                    "grading": {"mode": "automatic", "passing_score": 70}
                }
            },
            {
                "title": "Jeopardy CTF Sinovi (CTF Lab)",
                "slug": "template-ctf-jeopardy-set",
                "description": "Kriptografiya, steganografiya va teskari muhandislik CTF musobaqa shabloni",
                "lab_type": "ctf",
                "difficulty": "hard",
                "category": "cryptography",
                "is_system": True,
                "config": {
                    "schema_version": "1.0",
                    "lab": {
                        "title": "Jeopardy CTF Sinovlari",
                        "slug": "jeopardy-ctf-challenges",
                        "description": "Bir nechta toifadagi qiyin topshiriqlarni yechish va flaglarni topish.",
                        "category": "cryptography",
                        "lab_type": "ctf",
                        "difficulty": "hard",
                        "estimated_minutes": 120
                    },
                    "environment": {
                        "type": "ctf",
                        "format": "jeopardy",
                        "challenge_categories": ["crypto", "forensics", "reverse", "web"],
                        "dynamic_scoring": False,
                        "decay_limit": 10,
                        "minimum_points": 50
                    },
                    "resources": {
                        "cpu": 1.0,
                        "memory_mb": 1024,
                        "storage_mb": 2048,
                        "timeout_minutes": 120,
                        "max_attempts": 20,
                        "network_access": "none"
                    },
                    "tasks": [
                        {
                            "id": "task-1",
                            "title": "RSA Kuchsiz Kalit Tahlili",
                            "description": "Kichik modul e=3 va qisqa n yordamida shifrlangan xabarni oching.",
                            "instructions": "Faktoring yordamida xususiy kalit d ni hisoblang va flagni oching.",
                            "points": 200,
                            "difficulty": "hard",
                            "order": 1,
                            "hints": [
                                {"id": "hint-1", "text": "Wiener attack yoki Fermat factorization tekshirib ko'ring", "cost_points": 30, "penalty_percent": 15}
                            ],
                            "flags": [
                                {
                                    "id": "flag-1",
                                    "flag_value": "FLAG{rsa_small_primes_cracked}",
                                    "is_case_sensitive": True,
                                    "normalize_whitespace": True,
                                    "points": 200,
                                    "max_attempts": 10
                                }
                            ]
                        }
                    ],
                    "validation": {"mode": "flag", "global_flags": []},
                    "access": {"visibility": "public", "requires_enrollment": False},
                    "grading": {"mode": "automatic", "passing_score": 80}
                }
            }
        ]

        for item in templates_data:
            existing = await LabRepository.get_template_by_slug(db, item["slug"])
            if not existing:
                template = LabTemplate(
                    title=item["title"],
                    slug=item["slug"],
                    description=item["description"],
                    lab_type=item["lab_type"],
                    difficulty=item["difficulty"],
                    category=item["category"],
                    config=item["config"],
                    is_system=True
                )
                await LabRepository.create_template(db, template)

    @classmethod
    async def create_lab_from_template(
        cls,
        db: AsyncSession,
        template_id: uuid.UUID,
        new_title: str,
        new_slug: str,
        user: User,
        ip_address: Optional[str] = None
    ) -> Lab:
        template = await LabRepository.get_template_by_id(db, template_id)
        if not template:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shablon topilmadi")

        # Clone config and update title/slug
        cloned_config = copy.deepcopy(template.config)
        cloned_config["lab"]["title"] = new_title
        cloned_config["lab"]["slug"] = new_slug

        # Create as new lab
        return await cls.create_lab(db, cloned_config, user, ip_address=ip_address)
