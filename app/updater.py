"""Actualizador manual conectado a GitHub Releases.
Nunca consulta internet en segundo plano al abrir la app: solo se ejecuta cuando
el usuario pulsa 'Buscar actualizaciones'.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Callable

import httpx

from app.paths import get_data_dir, is_frozen
from app.version import APP_VERSION, DEFAULT_GITHUB_REPO

SETTINGS_FILE = get_data_dir() / "settings.json"
UPDATES_DIR = get_data_dir() / "updates"


def _load_settings() -> dict[str, Any]:
    if SETTINGS_FILE.exists():
        try:
            return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_settings(data: dict[str, Any]) -> None:
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def get_github_repo() -> str:
    settings = _load_settings()
    saved = str(settings.get("github_repo") or "").strip()
    return saved or DEFAULT_GITHUB_REPO.strip()


def set_github_repo(repo: str) -> str:
    clean = normalize_github_repo(repo)
    settings = _load_settings()
    settings["github_repo"] = clean
    _save_settings(settings)
    return clean


def normalize_github_repo(raw: str) -> str:
    """Acepta 'usuario/repo' o una URL 'https://github.com/usuario/repo'."""
    text = (raw or "").strip()
    if not text:
        return ""
    m = re.search(r"github\.com[:/]([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)", text)
    if m:
        text = m.group(1)
    text = text.rstrip("/")
    if text.endswith(".git"):
        text = text[:-4]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", text):
        raise ValueError("Formato de repositorio inválido. Usa 'usuario/repositorio'.")
    return text


def parse_semver(version_str: str) -> tuple[int, ...]:
    cleaned = re.sub(r"^[vV]", "", (version_str or "").strip())
    nums = re.findall(r"\d+", cleaned)
    if not nums:
        return (0, 0, 0)
    parts = [int(x) for x in nums[:4]]
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def is_newer_version(latest: str, current: str = APP_VERSION) -> bool:
    return parse_semver(latest) > parse_semver(current)


def _extract_sha256_from_text(text: str, asset_name: str = "") -> str:
    if not text:
        return ""
    # Buscar línea que contenga el nombre del archivo + hash SHA256
    if asset_name:
        for line in text.splitlines():
            if asset_name.lower() in line.lower():
                m = re.search(r"\b([a-fA-F0-9]{64})\b", line)
                if m:
                    return m.group(1).lower()
    # Buscar etiqueta explícita SHA256: <hash>
    m = re.search(r"sha[-_]?256[:\s`]+([a-fA-F0-9]{64})", text, flags=re.IGNORECASE)
    if m:
        return m.group(1).lower()
    return ""


def check_github_update(repo_override: str = "") -> dict[str, Any]:
    """Consulta el último Release publicado en GitHub (comprobación manual)."""
    repo = normalize_github_repo(repo_override) if repo_override.strip() else get_github_repo()
    if not repo:
        raise ValueError(
            "Todavía no configuraste el repositorio de GitHub (formato 'usuario/repositorio')."
        )

    api_url = f"https://api.github.com/repos/{repo}/releases/latest"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"TranscriptorConoSur/{APP_VERSION}",
    }

    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        resp = client.get(api_url, headers=headers)
        if resp.status_code == 404:
            raise RuntimeError(
                f"No se encontró ningún Release publicado en github.com/{repo} "
                "(verifica que el repositorio sea público y tenga al menos un Release)."
            )
        if resp.status_code == 403:
            raise RuntimeError(
                "GitHub limitó temporalmente las consultas desde tu IP. Intenta de nuevo en unos minutos."
            )
        resp.raise_for_status()
        rel = resp.json()

        tag_name = str(rel.get("tag_name") or "").strip()
        latest_ver = re.sub(r"^[vV]", "", tag_name) or tag_name
        release_notes = str(rel.get("body") or "").strip()
        assets = rel.get("assets") or []

        # Buscar el instalador Windows .exe (priorizando *Setup*.exe)
        setup_asset = None
        sha_asset = None
        for a in assets:
            name = str(a.get("name") or "")
            lower = name.lower()
            if lower.endswith(".exe"):
                if "setup" in lower or setup_asset is None:
                    setup_asset = a
            elif lower.endswith(".sha256") or lower.endswith(".sha256.txt"):
                sha_asset = a

        expected_sha256 = ""
        asset_name = str(setup_asset.get("name") or "") if setup_asset else ""
        if sha_asset and sha_asset.get("browser_download_url"):
            try:
                sha_resp = client.get(str(sha_asset["browser_download_url"]), headers=headers)
                if sha_resp.status_code == 200:
                    expected_sha256 = _extract_sha256_from_text(sha_resp.text, asset_name)
                    if not expected_sha256:
                        m = re.search(r"\b([a-fA-F0-9]{64})\b", sha_resp.text)
                        if m:
                            expected_sha256 = m.group(1).lower()
            except Exception:
                pass
        if not expected_sha256:
            expected_sha256 = _extract_sha256_from_text(release_notes, asset_name)

    return {
        "repo": repo,
        "current_version": APP_VERSION,
        "latest_version": latest_ver,
        "update_available": is_newer_version(latest_ver, APP_VERSION),
        "release_name": str(rel.get("name") or tag_name),
        "release_notes": release_notes,
        "release_url": str(rel.get("html_url") or f"https://github.com/{repo}/releases"),
        "published_at": str(rel.get("published_at") or ""),
        "asset_name": asset_name,
        "asset_url": str(setup_asset.get("browser_download_url") or "") if setup_asset else "",
        "asset_size_bytes": int(setup_asset.get("size") or 0) if setup_asset else 0,
        "expected_sha256": expected_sha256,
        "is_frozen_app": is_frozen(),
    }


def download_installer(
    download_url: str,
    filename: str,
    expected_sha256: str = "",
    on_progress: Callable[[int, str], None] | None = None,
) -> Path:
    """Descarga el instalador Setup.exe verificando opcionalmente su SHA-256."""
    UPDATES_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = Path(filename or "TranscriptorConoSur_Setup.exe").name
    if not safe_name.lower().endswith(".exe"):
        safe_name += ".exe"
    dest = UPDATES_DIR / safe_name
    tmp = dest.with_suffix(".exe.part")

    headers = {"User-Agent": f"TranscriptorConoSur/{APP_VERSION}"}
    hasher = hashlib.sha256()

    if on_progress:
        on_progress(2, f"Descargando {safe_name}...")

    with httpx.stream("GET", download_url, headers=headers, follow_redirects=True, timeout=300.0) as resp:
        resp.raise_for_status()
        total = int(resp.headers.get("content-length", "0") or 0)
        downloaded = 0
        with open(tmp, "wb") as f:
            for chunk in resp.iter_bytes(chunk_size=131072):
                f.write(chunk)
                hasher.update(chunk)
                downloaded += len(chunk)
                if on_progress and total > 0:
                    pct = min(98, int(downloaded * 100 / total))
                    mb_done = downloaded / (1024 * 1024)
                    mb_tot = total / (1024 * 1024)
                    on_progress(pct, f"Descargando actualización... {pct}% ({mb_done:.1f} / {mb_tot:.1f} MB)")

    actual_sha = hasher.hexdigest().lower()
    if expected_sha256 and actual_sha != expected_sha256.lower():
        tmp.unlink(missing_ok=True)
        raise RuntimeError(
            "La verificación de integridad SHA-256 falló. El archivo descargado podría estar corrupto."
        )

    tmp.replace(dest)
    if on_progress:
        verif = " (SHA-256 verificado)" if expected_sha256 else ""
        on_progress(100, f"Descarga completa{verif}. Iniciando instalador...")
    return dest


def launch_installer_and_shutdown(
    installer_path: Path,
    shutdown_callback: Callable[[], None] | None = None,
) -> None:
    """Lanza el instalador Inno Setup en modo silencioso y cierra esta instancia."""
    if not installer_path.exists() or installer_path.suffix.lower() != ".exe":
        raise FileNotFoundError(f"Instalador no válido: {installer_path}")

    creation_flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
        subprocess, "CREATE_NEW_PROCESS_GROUP", 0
    )
    subprocess.Popen(
        [
            str(installer_path),
            "/SILENT",
            "/CLOSEAPPLICATIONS",
            "/RESTARTAPPLICATIONS",
        ],
        creationflags=creation_flags,
        close_fds=True,
    )

    # Dar un margen breve para devolver la respuesta HTTP antes de cerrar la app
    def _delayed_exit() -> None:
        time.sleep(1.2)
        if shutdown_callback:
            try:
                shutdown_callback()
            except Exception:
                pass
        os._exit(0)

    threading.Thread(target=_delayed_exit, daemon=True).start()
