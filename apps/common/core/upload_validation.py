import os
from pathlib import Path

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".gif", ".webp")
MAX_IMAGE_SIZE = 5 * 1024 * 1024
FORBIDDEN_EXTENSIONS = (
    ".exe",
    ".bat",
    ".cmd",
    ".com",
    ".msi",
    ".scr",
    ".ps1",
    ".sh",
    ".bin",
    ".dll",
    ".so",
    ".dmg",
    ".apk",
    ".jar",
)

JPEG_SIGNATURES = (lambda header: header.startswith(b"\xff\xd8\xff"),)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
GIF_SIGNATURES = (b"GIF87a", b"GIF89a")
WEBP_SIGNATURE = (b"RIFF", b"WEBP")
IMAGE_SIGNATURES = (
    JPEG_SIGNATURES[0],
    lambda header: header.startswith(PNG_SIGNATURE),
    lambda header: header.startswith(GIF_SIGNATURES),
    lambda header: (
        header.startswith(WEBP_SIGNATURE[0]) and header[8:12] == WEBP_SIGNATURE[1]
    ),
)


def format_size(max_size):
    """Devuelve un tamaño máximo en una unidad legible."""
    if max_size % (1024 * 1024 * 1024) == 0:
        return f"{max_size // (1024 * 1024 * 1024)} GB"
    if max_size % (1024 * 1024) == 0:
        return f"{max_size // (1024 * 1024)} MB"
    return f"{max_size} bytes"


def validate_upload_file(uploaded_file, allowed_extensions, max_size, field_name):
    """Valida la extensión declarada y el tamaño de una carga."""
    if not uploaded_file:
        return

    extension = os.path.splitext(uploaded_file.name)[1].lower()
    if extension not in allowed_extensions:
        allowed_names = ", ".join(
            item.lstrip(".").upper() for item in allowed_extensions
        )
        raise ValidationError(
            _("Formato no válido para %(field)s. Solo se permiten: %(allowed)s."),
            code="invalid_extension",
            params={"field": field_name, "allowed": allowed_names},
        )

    if uploaded_file.size is not None and uploaded_file.size > max_size:
        raise ValidationError(
            _("El archivo de %(field)s no puede superar %(max)s."),
            code="file_too_large",
            params={"field": field_name, "max": format_size(max_size)},
        )


def validate_file_signature(uploaded_file, signatures, field_name):
    """Rechaza archivos renombrados cuya cabecera no coincide."""
    if not uploaded_file:
        return

    header = uploaded_file.read(32)
    uploaded_file.seek(0)
    if signatures and not any(check(header) for check in signatures):
        raise ValidationError(
            _("El archivo de %(field)s no coincide con un formato permitido."),
            code="invalid_file_signature",
            params={"field": field_name},
        )


def validate_forbidden_extensions(uploaded_file, field_name):
    """Bloquea extensiones ejecutables aunque el archivo se haya renombrado."""
    if not uploaded_file:
        return

    suffixes = [suffix.lower() for suffix in Path(uploaded_file.name).suffixes]
    forbidden = next(
        (suffix for suffix in suffixes if suffix in FORBIDDEN_EXTENSIONS),
        None,
    )
    if forbidden:
        raise ValidationError(
            _("No se permiten archivos de tipo %(ext)s para %(field)s."),
            code="forbidden_file_type",
            params={"ext": forbidden, "field": field_name},
        )
