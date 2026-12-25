import json
import os

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from apps.common.core.upload_validation import (
    GIF_SIGNATURES,
    IMAGE_EXTENSIONS,
    IMAGE_SIGNATURES,
    JPEG_SIGNATURES,
    MAX_IMAGE_SIZE,
    PNG_SIGNATURE,
    WEBP_SIGNATURE,
    validate_file_signature,
    validate_forbidden_extensions,
    validate_upload_file,
)

VIDEO_EXTENSIONS = (".mp4", ".webm")
MAX_QUESTION_IMAGE_SIZE = 10 * 1024 * 1024  # 10 MB

# Extensiones de Archivo permitidas para el contenido genérico "archivo"
FILE_EXTENSIONS = (
    ".pdf",
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
    ".ppt",
    ".pptx",
    ".txt",
    ".md",
    ".csv",
    ".py",
    ".java",
    ".c",
    ".cpp",
    ".cs",
    ".go",
    ".rs",
    ".sql",
    ".json",
    ".zip",
    ".rar",
    ".7z",
    ".js",  # Permitido para bloques de archivo.
    ".ipynb",  # Permitido para cuadernos de Jupyter.
)
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100 MB

# Firmas mágicas de cabecera para verificar el contenido real
MP4_SIGNATURES = (lambda h: len(h) >= 8 and h[4:8] == b"ftyp",)
WEBM_SIGNATURES = (lambda h: h.startswith(b"\x1a\x45\xdf\xa3"),)


def validate_generic_file_content(uploaded_file, field_name="archivo"):
    """Verifica firmas conocidas y que los formatos de texto sean texto real."""
    if not uploaded_file:
        return
    ext = os.path.splitext(uploaded_file.name)[1].lower()
    declared_mime = (getattr(uploaded_file, "content_type", "") or "").lower()
    header = uploaded_file.read(4096)
    uploaded_file.seek(0)
    executable = (
        header.startswith(b"MZ")
        or header.startswith(b"\x7fELF")
        or header.startswith((b"\xfe\xed\xfa", b"\xcf\xfa\xed\xfe"))
        or header.startswith(b"#!")
    )
    signatures = {
        ".pdf": lambda value: value.startswith(b"%PDF-"),
        ".zip": lambda value: value.startswith(b"PK\x03\x04"),
        ".docx": lambda value: value.startswith(b"PK\x03\x04"),
        ".xlsx": lambda value: value.startswith(b"PK\x03\x04"),
        ".pptx": lambda value: value.startswith(b"PK\x03\x04"),
        ".doc": lambda value: value.startswith(b"\xd0\xcf\x11\xe0"),
        ".xls": lambda value: value.startswith(b"\xd0\xcf\x11\xe0"),
        ".ppt": lambda value: value.startswith(b"\xd0\xcf\x11\xe0"),
        ".rar": lambda value: value.startswith(
            (b"Rar!\x1a\x07\x00", b"Rar!\x1a\x07\x01\x00")
        ),
        ".7z": lambda value: value.startswith(b"7z\xbc\xaf\x27\x1c"),
    }
    textual = {
        ".txt",
        ".md",
        ".csv",
        ".py",
        ".java",
        ".c",
        ".cpp",
        ".cs",
        ".go",
        ".rs",
        ".sql",
        ".json",
        ".js",
        ".ipynb",
    }
    mime_by_extension = {
        ".pdf": {"application/pdf"},
        ".zip": {"application/zip", "application/x-zip-compressed"},
        ".doc": {"application/msword", "application/octet-stream"},
        ".docx": {
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        },
        ".xls": {"application/vnd.ms-excel", "application/octet-stream"},
        ".xlsx": {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"},
        ".ppt": {"application/vnd.ms-powerpoint", "application/octet-stream"},
        ".pptx": {
            "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        },
        ".rar": {
            "application/vnd.rar",
            "application/x-rar-compressed",
            "application/octet-stream",
        },
        ".7z": {"application/x-7z-compressed", "application/octet-stream"},
        ".json": {"application/json", "text/json"},
        ".ipynb": {"application/json", "application/x-ipynb+json"},
        ".js": {"text/javascript", "application/javascript"},
    }
    allowed_mimes = mime_by_extension.get(ext)
    mime_valid = (
        not declared_mime
        or (ext in textual and declared_mime.startswith("text/"))
        or not allowed_mimes
        or declared_mime in allowed_mimes
    )
    valid = not executable and mime_valid
    if valid and ext in signatures:
        valid = signatures[ext](header)
    elif valid and ext in textual:
        try:
            header.decode("utf-8")
            valid = b"\x00" not in header
        except UnicodeDecodeError:
            valid = False
    if not valid:
        raise ValidationError(
            _("El contenido de %(field)s no coincide con su formato declarado."),
            code="invalid_file_content",
            params={"field": field_name},
        )


def validate_notebook_json(uploaded_file, field_name="archivo"):
    """Exige que los archivos .ipynb tengan la estructura mínima de Jupyter."""
    if not uploaded_file or not uploaded_file.name.lower().endswith(".ipynb"):
        return
    try:
        payload = json.load(uploaded_file)
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError) as exc:
        raise ValidationError(
            _("El notebook de %(field)s debe contener JSON vÃ¡lido."),
            code="invalid_notebook_json",
            params={"field": field_name},
        ) from exc
    finally:
        uploaded_file.seek(0)
    if not isinstance(payload, dict) or not isinstance(payload.get("cells"), list):
        raise ValidationError(
            _("El notebook de %(field)s debe tener una lista de celdas."),
            code="invalid_notebook_schema",
            params={"field": field_name},
        )
