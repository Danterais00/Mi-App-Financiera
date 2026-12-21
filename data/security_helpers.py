from __future__ import annotations
import html
from urllib.parse import urlparse

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB


def escapar_texto_ui(valor: object) -> str:
    if valor is None:
        return ""
    return html.escape(str(valor), quote=True)


def validar_url_segura(url: object) -> str | None:
    if not isinstance(url, str):
        return None
    limpia = url.strip()
    if not limpia:
        return None
    parsed = urlparse(limpia)
    if parsed.scheme.lower() not in {"http", "https"}:
        return None
    if not parsed.netloc:
        return None
    return limpia


def validar_tamano_archivo(size_bytes: int | None, max_bytes: int = MAX_UPLOAD_BYTES) -> bool:
    if size_bytes is None or size_bytes < 0:
        return False
    return size_bytes <= max_bytes
