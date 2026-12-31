"""Pre-procesamiento de audio optimizado para notas de voz de WhatsApp (.ogg/Opus)
y grabaciones con micrófono de celular usando el binario ffmpeg embebido.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Callable

import imageio_ffmpeg
import soundfile as sf


def get_ffmpeg_path() -> str:
    return imageio_ffmpeg.get_ffmpeg_exe()


def preprocess_audio(
    input_path: Path,
    output_wav_path: Path,
    enhance_whatsapp: bool = True,
    on_progress: Callable[[str], None] | None = None,
) -> dict:
    """Convierte cualquier audio/video a WAV PCM 16 kHz mono.

    Si enhance_whatsapp=True aplica una cadena de filtros diseñada para mejorar
    notas de voz comprimidas de WhatsApp y conversaciones donde una persona
    está más lejos del micrófono que otra:
      1. Filtro pasa-altos (80 Hz) y pasa-bajos (7600 Hz): limpia retumbos y siseo.
      2. Reducción suave de ruido de fondo (afftdn).
      3. Compresión dinámica (acompressor): sube voces lejanas sin saturar las cercanas.
      4. Normalización de sonoridad EBU R128 (loudnorm).
    """
    ffmpeg = get_ffmpeg_path()
    output_wav_path.parent.mkdir(parents=True, exist_ok=True)

    if on_progress:
        mode = "limpieza y nivelación WhatsApp" if enhance_whatsapp else "conversión estándar"
        on_progress(f"Pre-procesando audio ({mode})...")

    cmd = [ffmpeg, "-y", "-i", str(input_path)]

    if enhance_whatsapp:
        # dynaudnorm nivela voces lejanas y cercanas cuadro por cuadro sin
        # suprimir consonantes ni borrar voces suaves de fondo (evita el
        # efecto destructivo de afftdn agresivo sobre Opus de WhatsApp).
        af_chain = (
            "highpass=f=70,"
            "lowpass=f=7800,"
            "dynaudnorm=f=150:g=15:p=0.92:m=12:s=5"
        )
        cmd.extend(["-af", af_chain])

    cmd.extend(
        [
            "-ac", "1",
            "-ar", "16000",
            "-c:a", "pcm_s16le",
            str(output_wav_path),
        ]
    )

    proc = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if proc.returncode != 0 or not output_wav_path.exists():
        # Si la cadena de filtros falla en algún audio atípico, reintentar sin filtros
        if enhance_whatsapp:
            if on_progress:
                on_progress("Reintentando conversión de audio sin filtros avanzados...")
            return preprocess_audio(
                input_path=input_path,
                output_wav_path=output_wav_path,
                enhance_whatsapp=False,
                on_progress=on_progress,
            )
        raise RuntimeError(f"Error al convertir audio con ffmpeg: {proc.stderr[-600:]}")

    info = sf.info(str(output_wav_path))
    return {
        "wav_path": str(output_wav_path),
        "duration_sec": round(float(info.duration), 2),
        "sample_rate": int(info.samplerate),
        "enhanced": enhance_whatsapp,
    }
