import os
import uuid
import asyncio
from pathlib import Path
from fastapi import UploadFile, HTTPException, status
from typing import Optional, Set

ALLOWED_IMAGE_TYPES: Set[str] = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_DOC_TYPES: Set[str] = {"application/pdf", "text/plain", "application/zip", "application/x-zip-compressed"}

MAX_IMAGE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_DOC_SIZE_BYTES = 50 * 1024 * 1024    # 50 MB

STORAGE_BASE_DIR = Path(__file__).resolve().parent.parent.parent / "storage" / "uploads"


class StorageService:
    def __init__(self, base_dir: Path = STORAGE_BASE_DIR):
        self.base_dir = base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _sync_write_file(self, file_path: Path, content: bytes) -> None:
        with open(file_path, "wb") as out_file:
            out_file.write(content)

    async def save_file(
        self,
        file: UploadFile,
        subfolder: str = "general",
        allowed_types: Optional[Set[str]] = None,
        max_size_bytes: int = MAX_DOC_SIZE_BYTES,
    ) -> str:
        """
        Validates content-type and size, stores file safely, and returns stored path/URL.
        """
        if allowed_types and file.content_type not in allowed_types:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Fayl turi ruxsat etilmagan: {file.content_type}. Ruxsat etilgan turlar: {', '.join(allowed_types)}"
            )

        # Read content and enforce size
        content = await file.read()
        if len(content) > max_size_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Fayl hajmi ruxsat etilgan limitdan ({max_size_bytes // (1024 * 1024)} MB) oshib ketdi"
            )

        ext = Path(file.filename or "").suffix.lower()
        if not ext and file.content_type:
            ext = "." + file.content_type.split("/")[-1]

        safe_filename = f"{uuid.uuid4()}{ext}"
        target_dir = self.base_dir / subfolder
        target_dir.mkdir(parents=True, exist_ok=True)
        file_path = target_dir / safe_filename

        await asyncio.to_thread(self._sync_write_file, file_path, content)
        return f"/uploads/{subfolder}/{safe_filename}"


storage_service = StorageService()
