"""Gestión de rutas compatible tanto con desarrollo local como con ejecutable
empaquetado con PyInstaller (donde el directorio de instalación es de solo lectura
y los modelos/trabajos deben guardarse en %LOCALAPPDATA%\\TranscriptorConoSur).
"""

from __future__ import annotations

import os
import shutil
import sys
import time
from pathlib import Path

APP_NAME = "TranscriptorConoSur"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"))


def get_resource_dir() -> Path:
    """Carpeta de recursos empaquetados (web/, assets/)."""
    if is_frozen():
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent


def get_data_dir() -> Path:
    """Carpeta escribible para modelos descargados, audios temporales y logs."""
    if is_frozen():
        base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
        data_dir = base / APP_NAME
    else:
        data_dir = Path(__file__).resolve().parent.parent
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_web_dir() -> Path:
    return get_resource_dir() / "web"


def get_assets_dir() -> Path:
    return get_resource_dir() / "assets"


def get_diarization_models_dir() -> Path:
    d = get_data_dir() / "models" / "diarization"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_jobs_dir() -> Path:
    d = get_data_dir() / "workspace_jobs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_logs_dir() -> Path:
    d = get_data_dir() / "logs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def cleanup_old_jobs(max_age_days: int = 7) -> None:
    """Elimina carpetas de audios temporales con más de `max_age_days` días."""
    jobs_dir = get_jobs_dir()
    cutoff = time.time() - (max_age_days * 86400)
    try:
        for child in jobs_dir.iterdir():
            if child.is_dir() and child.stat().st_mtime < cutoff:
                shutil.rmtree(child, ignore_errors=True)
    except OSError:
        pass
