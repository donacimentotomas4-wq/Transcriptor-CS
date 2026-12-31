"""Punto de entrada nativo de escritorio para Windows (PyInstaller + pywebview + FastAPI).
Abre la aplicación en una ventana nativa sin consola negra, con diálogo nativo
'Guardar como...' para exportar transcripciones.
"""

from __future__ import annotations

import logging
import os
import socket
import sys
import threading
import time
from pathlib import Path

from app.paths import get_assets_dir, get_logs_dir


def _setup_logging() -> logging.Logger:
    log_file = get_logs_dir() / "app.log"
    # En builds --windowed de PyInstaller, sys.stdout y sys.stderr pueden ser None
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[logging.FileHandler(log_file, encoding="utf-8")],
    )
    return logging.getLogger("transcriptor.desktop")


def _pick_free_port(preferred: int = 8765) -> int:
    for candidate in (preferred, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", candidate))
                return int(s.getsockname()[1])
            except OSError:
                continue
    raise RuntimeError("No se encontró un puerto local disponible.")


def _wait_for_server(port: int, timeout_sec: float = 20.0) -> bool:
    import httpx

    deadline = time.time() + timeout_sec
    url = f"http://127.0.0.1:{port}/api/config"
    while time.time() < deadline:
        try:
            r = httpx.get(url, timeout=1.0)
            if r.status_code == 200:
                return True
        except Exception:
            pass
        time.sleep(0.15)
    return False


class DesktopApi:
    """Puente JS -> Python para diálogos nativos de Windows."""

    def __init__(self) -> None:
        self._window = None
        self._shutdown_cb = None

    def attach_window(self, window) -> None:
        self._window = window

    def save_export(self, filename: str, fmt: str, content: str) -> dict:
        import webview

        if self._window is None:
            return {"saved": False, "error": "Ventana no inicializada."}

        ext = fmt.lower().strip(".")
        file_types = {
            "txt": ("Texto (*.txt)",),
            "srt": ("Subtítulos SRT (*.srt)",),
            "vtt": ("Subtítulos WebVTT (*.vtt)",),
            "json": ("Datos JSON (*.json)",),
        }.get(ext, ("Todos los archivos (*.*)",))

        result = self._window.create_file_dialog(
            webview.FileDialog.SAVE if hasattr(webview, "FileDialog") else webview.SAVE_DIALOG,
            save_filename=filename,
            file_types=file_types,
        )
        if not result:
            return {"saved": False, "cancelled": True}

        target_path = result[0] if isinstance(result, (list, tuple)) else result
        Path(target_path).write_text(content, encoding="utf-8")
        return {"saved": True, "path": str(target_path)}

    def install_local_update(self) -> dict:
        import webview
        from app.updater import launch_installer_and_shutdown

        if self._window is None:
            return {"ok": False, "error": "Ventana no inicializada."}

        result = self._window.create_file_dialog(
            webview.FileDialog.OPEN if hasattr(webview, "FileDialog") else webview.OPEN_DIALOG,
            allow_multiple=False,
            file_types=("Instalador de Windows (*.exe)",),
        )
        if not result:
            return {"ok": False, "cancelled": True}

        target_path = Path(result[0] if isinstance(result, (list, tuple)) else result)
        launch_installer_and_shutdown(target_path, shutdown_callback=self._shutdown_cb)
        return {"ok": True, "path": str(target_path)}

    def set_shutdown_callback(self, cb) -> None:
        self._shutdown_cb = cb


def main() -> None:
    logger = _setup_logging()
    smoke_test = "--smoke-test" in sys.argv

    try:
        import uvicorn
        from app.main import app as fastapi_app, set_shutdown_callback
    except Exception:
        logger.exception("Error importando backend FastAPI")
        raise

    port = _pick_free_port(8765)
    config = uvicorn.Config(
        fastapi_app,
        host="127.0.0.1",
        port=port,
        log_config=None,
        access_log=False,
    )
    server = uvicorn.Server(config)

    server_thread = threading.Thread(target=server.run, daemon=True)
    server_thread.start()

    if not _wait_for_server(port, timeout_sec=20.0):
        logger.error("El servidor interno no respondió a tiempo en puerto %s", port)
        raise RuntimeError("No se pudo iniciar el servidor interno de la aplicación.")

    logger.info("Servidor interno iniciado en http://127.0.0.1:%s", port)

    if smoke_test:
        # Verifica también que los motores nativos (ffmpeg, faster-whisper, sherpa-onnx) se carguen sin error
        from app.audio_prep import get_ffmpeg_path
        import faster_whisper
        import sherpa_onnx
        import soundfile

        ffmpeg_exe = get_ffmpeg_path()
        assert Path(ffmpeg_exe).exists(), f"ffmpeg no encontrado: {ffmpeg_exe}"
        logger.info("SMOKE TEST OK (port=%s, ffmpeg=%s)", port, ffmpeg_exe)
        server.should_exit = True
        server_thread.join(timeout=3.0)
        return

    import webview

    api = DesktopApi()
    icon_path = get_assets_dir() / "icon.ico"

    window = webview.create_window(
        title="Transcriptor Cono Sur & Andino — AR · BO · PE · PY",
        url=f"http://127.0.0.1:{port}",
        js_api=api,
        width=1280,
        height=840,
        min_size=(920, 640),
        background_color="#0f141b",
    )
    api.attach_window(window)

    def _request_shutdown() -> None:
        logger.info("Cerrando aplicación para aplicar actualización...")
        server.should_exit = True
        try:
            window.destroy()
        except Exception:
            pass

    api.set_shutdown_callback(_request_shutdown)
    set_shutdown_callback(_request_shutdown)

    def _on_closed() -> None:
        logger.info("Ventana cerrada; deteniendo servidor interno...")
        server.should_exit = True

    window.events.closed += _on_closed

    start_kwargs: dict = {"gui": "edgechromium"}
    if icon_path.exists():
        start_kwargs["icon"] = str(icon_path)

    try:
        webview.start(**start_kwargs)
    except TypeError:
        # Compatibilidad si la versión de pywebview no acepta 'icon' en start()
        start_kwargs.pop("icon", None)
        webview.start(**start_kwargs)
    finally:
        server.should_exit = True
        server_thread.join(timeout=3.0)


if __name__ == "__main__":
    main()
