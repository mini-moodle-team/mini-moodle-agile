"""Assignment upload validation and filesystem operations."""

import os
import uuid


def upload_limit_message(max_upload_bytes):
    return f"檔案超過 {max_upload_bytes // 1024 ** 2} MB"


def save_upload(upload, folder, allowed_extensions, max_upload_bytes):
    """Validate and save a new file, returning its display and stored names."""
    original_name = (upload.filename or "").replace("\\", "/").rsplit("/", 1)[-1].strip() if upload else ""
    if not original_name:
        raise ValueError("請選擇要繳交的檔案")
    extension = original_name.rsplit(".", 1)[-1].lower() if "." in original_name else ""
    if extension not in allowed_extensions:
        raise ValueError("只接受 " + "、".join(allowed_extensions) + " 檔案")
    upload.stream.seek(0, os.SEEK_END)
    size = upload.stream.tell()
    upload.stream.seek(0)
    if size > max_upload_bytes:
        raise ValueError(upload_limit_message(max_upload_bytes))
    stored_name = f"{uuid.uuid4().hex}.{extension}"
    upload.save(os.path.join(folder, stored_name))
    return original_name, stored_name


def remove_upload(folder, stored_name, *, missing_ok=True):
    """Delete an upload, optionally preserving the caller's strict failure path."""
    try:
        os.remove(os.path.join(folder, stored_name))
    except FileNotFoundError:
        if not missing_ok:
            raise
