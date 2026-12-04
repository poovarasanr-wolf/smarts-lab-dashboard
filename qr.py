"""Local-network URL detection and QR code helpers."""

import io
import socket

import qrcode

from config import (
    LOCAL_IP_FALLBACK,
    LOCAL_PORT,
    STUDENT_REQUEST_PATH,
    TRACK_REQUEST_PATH,
)


def local_ip() -> str:
    """Best-effort detection of the LAN IP, with a configured fallback."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except Exception:
        return LOCAL_IP_FALLBACK


def student_request_url() -> str:
    return f"http://{local_ip()}:{LOCAL_PORT}/{STUDENT_REQUEST_PATH}"


def track_request_url() -> str:
    return f"http://{local_ip()}:{LOCAL_PORT}/{TRACK_REQUEST_PATH}"


def qr_png_bytes(url: str) -> bytes:
    image = qrcode.make(url)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
