import os
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from ..auth import get_current_admin
from ..models import Admin
from ..config import settings
import httpx

router = APIRouter(prefix="/api/admin/uploads", tags=["uploads"])

UPLOAD_DIR = Path(__file__).resolve().parents[3] / "frontend" / "uploads"
ALLOWED = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


def _cloudinary_enabled() -> bool:
    return bool(
        os.getenv("CLOUDINARY_URL")
        or (
            os.getenv("CLOUDINARY_CLOUD_NAME")
            and os.getenv("CLOUDINARY_API_KEY")
            and os.getenv("CLOUDINARY_API_SECRET")
        )
    )


def _configure_cloudinary():
    import cloudinary

    # cloudinary reads CLOUDINARY_URL automatically; explicit config also works.
    cloudinary.config(
        cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
        api_key=os.getenv("CLOUDINARY_API_KEY"),
        api_secret=os.getenv("CLOUDINARY_API_SECRET"),
        secure=True,
    )


@router.post("/image")
async def upload_image(file: UploadFile = File(...), _: Admin = Depends(get_current_admin)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED:
        raise HTTPException(status_code=400, detail="Only image files are allowed (.jpg, .png, .webp, .gif)")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file")
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image too large (max 5MB)")
    name = f"{uuid4().hex}{suffix}"

    if settings.supabase_url and settings.supabase_service_key:
        base = settings.supabase_url.rstrip('/') + '/storage/v1'
        object_path = f"{settings.supabase_bucket}/{name}"
        mime = {'.jpg':'image/jpeg','.jpeg':'image/jpeg','.png':'image/png','.webp':'image/webp','.gif':'image/gif'}[suffix]
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(f"{base}/object/{object_path}", content=data, headers={"Authorization": f"Bearer {settings.supabase_service_key}", "apikey": settings.supabase_service_key, "Content-Type": mime, "x-upsert": "false"})
        if not response.is_success:
            raise HTTPException(status_code=502, detail="Supabase image upload failed")
        return {"ok": True, "url": f"{base}/object/public/{object_path}", "filename": file.filename}

    # Preferred for Render/Railway/Fly: Cloudinary (free tier, persistent public URLs)
    if _cloudinary_enabled():
        try:
            import cloudinary.uploader
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Cloudinary SDK not installed: {e}")
        _configure_cloudinary()
        folder = os.getenv("CLOUDINARY_FOLDER", "bcl-arena")
        try:
            uploaded = cloudinary.uploader.upload(
                data,
                folder=folder,
                public_id=Path(name).stem,
                resource_type="image",
                overwrite=False,
            )
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"Cloudinary upload failed: {e}")
        url = uploaded.get("secure_url") or uploaded.get("url")
        if not url:
            raise HTTPException(status_code=502, detail="Cloudinary upload did not return a URL")
        return {"ok": True, "url": url, "filename": file.filename}

    # Existing Vercel Blob support
    if os.getenv("VERCEL") == "1":
        if not any(os.getenv(key) for key in ("BLOB_STORE_ID", "BLOB_READ_WRITE_TOKEN", "VERCEL_BLOB_READ_WRITE_TOKEN")):
            raise HTTPException(
                status_code=503,
                detail="Image uploads need Cloudinary (set CLOUDINARY_* env vars) or a Vercel Blob store",
            )
        from vercel import blob

        uploaded = await blob.put_blob(
            f"uploads/{name}",
            data,
            access="public",
            content_type=file.content_type or "application/octet-stream",
        )
        return {"ok": True, "url": uploaded.url, "filename": file.filename}

    # Local development fallback (ephemeral on many free hosts)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    dest = UPLOAD_DIR / name
    dest.write_bytes(data)
    return {"ok": True, "url": f"/uploads/{name}", "filename": file.filename}
