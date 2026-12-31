"""Motor de transcripción local en CPU basado en faster-whisper (CTranslate2 int8)
con soporte para modelos afinados para español de Latinoamérica y marcas de tiempo
por palabra para alinear con precisión los cambios de locutor.
"""

from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np
import soundfile as sf
from faster_whisper import WhisperModel

from app.hardware import HardwareProfile, detect_hardware_profile

MODEL_PRESETS: dict[str, dict[str, str]] = {
    "latam-turbo": {
        "repo": "nekusu/faster-whisper-large-v3-turbo-latam-int8-ct2",
        "label": "LatAm Turbo int8 (Recomendado AR/BO/PE/PY)",
        "description": "Basado en whisper-large-v3-turbo afinado para acentos de Latinoamérica y audio comprimido.",
    },
    "large-v3-turbo": {
        "repo": "large-v3-turbo",
        "label": "Whisper large-v3-turbo (General rápido)",
        "description": "Excelente equilibrio entre velocidad en CPU y precisión general.",
    },
    "medium": {
        "repo": "medium",
        "label": "Whisper medium (Equilibrado CPU)",
        "description": "Más liviano que large; buena opción para audios largos en CPU.",
    },
    "small": {
        "repo": "small",
        "label": "Whisper small (Rápido / pruebas)",
        "description": "Muy rápido para pruebas cortas, aunque menos preciso con lunfardo.",
    },
    "large-v3": {
        "repo": "large-v3",
        "label": "Whisper large-v3 (Máxima precisión, lento en CPU)",
        "description": "El modelo oficial más grande; recomendable para audios cortos sin apuro.",
    },
}


@dataclass
class WordTiming:
    start: float
    end: float
    word: str
    probability: float = 1.0


@dataclass
class TranscriptSegment:
    id: int
    start: float
    end: float
    text: str
    speaker: str = "Hablante 1"
    words: list[WordTiming] = field(default_factory=list)


_MODEL_CACHE: dict[str, WhisperModel] = {}
_CACHE_LOCK = threading.Lock()


def resolve_model_repo(model_key: str, custom_repo: str = "") -> str:
    if model_key == "custom" and custom_repo.strip():
        return custom_repo.strip()
    if model_key in MODEL_PRESETS:
        return MODEL_PRESETS[model_key]["repo"]
    return model_key


def get_whisper_model(
    model_repo: str,
    hw: HardwareProfile | None = None,
    on_progress: Callable[[str], None] | None = None,
) -> tuple[WhisperModel, str, str]:
    profile = hw or detect_hardware_profile()
    device = profile.recommended_device
    compute_type = profile.recommended_compute_type
    cache_key = f"{model_repo}::{device}::{compute_type}"

    with _CACHE_LOCK:
        if cache_key in _MODEL_CACHE:
            return _MODEL_CACHE[cache_key], device, compute_type
        cpu_fallback_key = f"{model_repo}::cpu::int8"
        if device == "cuda" and cpu_fallback_key in _MODEL_CACHE:
            return _MODEL_CACHE[cpu_fallback_key], "cpu", "int8"

    if on_progress:
        dev_label = "GPU CUDA" if device == "cuda" else f"CPU ({profile.recommended_asr_threads} hilos)"
        on_progress(
            f"Cargando modelo '{model_repo}' en {dev_label} (la primera vez se descarga desde Hugging Face)..."
        )

    try:
        model = WhisperModel(
            model_repo,
            device=device,
            compute_type=compute_type,
            cpu_threads=profile.recommended_asr_threads,
            num_workers=1,
        )
    except Exception:
        if device != "cuda":
            raise
        if on_progress:
            on_progress("CUDA no disponible en tiempo de ejecución; cambiando automáticamente a CPU int8...")
        device = "cpu"
        compute_type = "int8"
        cache_key = f"{model_repo}::cpu::int8"
        model = WhisperModel(
            model_repo,
            device="cpu",
            compute_type="int8",
            cpu_threads=profile.recommended_asr_threads,
            num_workers=1,
        )

    with _CACHE_LOCK:
        _MODEL_CACHE[cache_key] = model
    return model, device, compute_type


def transcribe_audio(
    wav_path: Path,
    model_key: str = "latam-turbo",
    custom_repo: str = "",
    initial_prompt: str = "",
    language: str = "es",
    beam_size: int | None = None,
    vad_filter: bool = True,
    hw: HardwareProfile | None = None,
    on_progress: Callable[[str], None] | None = None,
) -> tuple[list[TranscriptSegment], dict]:
    """Transcribe un archivo WAV 16 kHz mono devolviendo segmentos con timestamps por palabra."""
    profile = hw or detect_hardware_profile()
    eff_beam = beam_size if beam_size is not None else profile.recommended_beam_size
    repo = resolve_model_repo(model_key, custom_repo)
    model, device_used, compute_used = get_whisper_model(repo, hw=profile, on_progress=on_progress)

    if on_progress:
        on_progress(f"Transcribiendo audio en {device_used.upper()} (con marcas por palabra)...")

    # Leer WAV 16 kHz mono directamente como numpy float32 para evitar
    # incompatibilidades de PyAV (av>=19 eliminó metadata_errors en av.open).
    audio_data, sr = sf.read(str(wav_path), dtype="float32")
    if audio_data.ndim > 1:
        audio_data = np.mean(audio_data, axis=1)
    audio_data = np.ascontiguousarray(audio_data, dtype=np.float32)

    vad_params = {
        "threshold": 0.20,
        "min_speech_duration_ms": 80,
        "min_silence_duration_ms": 500,
        "speech_pad_ms": 400,
    }

    segments_gen, info = model.transcribe(
        audio_data,
        language=None if language == "auto" else language,
        task="transcribe",
        beam_size=eff_beam,
        initial_prompt=initial_prompt or None,
        vad_filter=vad_filter,
        vad_parameters=vad_params,
        word_timestamps=True,
        condition_on_previous_text=True,
        temperature=(0.0, 0.2, 0.4, 0.6),
        compression_ratio_threshold=2.2,
        log_prob_threshold=-1.6,
        no_speech_threshold=0.82,
    )

    total_duration = float(getattr(info, "duration", 0.0) or 0.0)
    results: list[TranscriptSegment] = []

    for idx, seg in enumerate(segments_gen, start=1):
        text = (seg.text or "").strip()
        if not text:
            continue
        words: list[WordTiming] = []
        if seg.words:
            for w in seg.words:
                words.append(
                    WordTiming(
                        start=round(float(w.start), 3),
                        end=round(float(w.end), 3),
                        word=w.word,
                        probability=round(float(getattr(w, "probability", 1.0)), 3),
                    )
                )
        results.append(
            TranscriptSegment(
                id=idx,
                start=round(float(seg.start), 2),
                end=round(float(seg.end), 2),
                text=text,
                words=words,
            )
        )
        if on_progress and total_duration > 0:
            pct = min(99, int((seg.end / total_duration) * 100))
            on_progress(f"Transcribiendo... {pct}% ({seg.end:.0f}s / {total_duration:.0f}s)")

    meta = {
        "model_repo": repo,
        "device": device_used,
        "compute_type": compute_used,
        "beam_size": eff_beam,
        "language": getattr(info, "language", language),
        "language_probability": round(float(getattr(info, "language_probability", 1.0)), 3),
        "duration": round(total_duration, 2),
    }
    return results, meta


def transcribe_by_speaker_turns(
    wav_path: Path,
    turns: list,
    model_key: str = "latam-turbo",
    custom_repo: str = "",
    initial_prompt: str = "",
    language: str = "es",
    beam_size: int | None = None,
    merge_consecutive: bool = True,
    hw: HardwareProfile | None = None,
    on_progress: Callable[[str], None] | None = None,
) -> tuple[list[TranscriptSegment], dict]:
    """Transcribe turno por turno sobre los tramos detectados por la diarización.

    Evita que Whisper se "enganche" únicamente a la voz más fuerte cerca del
    micrófono e ignore voces más lejanas o respuestas cortas en la misma sala:
    cada turno se recorta con un margen breve, se normaliza individualmente en
    volumen y recibe el contexto de los últimos 2 turnos hablados.
    """
    profile = hw or detect_hardware_profile()
    eff_beam = beam_size if beam_size is not None else profile.recommended_beam_size
    repo = resolve_model_repo(model_key, custom_repo)
    model, device_used, compute_used = get_whisper_model(repo, hw=profile, on_progress=on_progress)

    audio_data, sr = sf.read(str(wav_path), dtype="float32")
    if audio_data.ndim > 1:
        audio_data = np.mean(audio_data, axis=1)
    audio_data = np.ascontiguousarray(audio_data, dtype=np.float32)
    total_duration = len(audio_data) / float(sr) if sr else 0.0

    # Normalizar etiquetas de hablante por orden de aparición
    speaker_order: dict[int, str] = {}

    def label_for(spk_id: int) -> str:
        if spk_id < 0:
            return "Voz de fondo"
        if spk_id not in speaker_order:
            speaker_order[spk_id] = f"Hablante {len(speaker_order) + 1}"
        return speaker_order[spk_id]

    # Eliminar turnos duplicados por solapamiento (>75% del mismo tramo temporal)
    # y fusionar turnos contiguos del mismo locutor (pausa < 1.2s) para acelerar CPU
    compact_turns: list[tuple[float, float, int]] = []
    for t in turns:
        s_t, e_t, spk_t = float(t.start), float(t.end), int(t.speaker_id)
        dur_t = max(0.01, e_t - s_t)
        if compact_turns:
            prev_s, prev_e, prev_spk = compact_turns[-1]
            overlap = min(e_t, prev_e) - max(s_t, prev_s)
            min_dur = min(dur_t, max(0.01, prev_e - prev_s))
            if overlap > 0 and (overlap / min_dur) >= 0.70:
                # Conservar el turno más largo del mismo instante para no duplicar texto
                if dur_t > (prev_e - prev_s):
                    compact_turns[-1] = (s_t, e_t, spk_t)
                continue
            if prev_spk == spk_t and (s_t - prev_e) < 1.2:
                compact_turns[-1] = (prev_s, max(prev_e, e_t), prev_spk)
                continue
        compact_turns.append((s_t, e_t, spk_t))

    # Detectar huecos grandes (>= 0.9s) con energía de voz que el diarizador pudo haber pasado por alto
    enriched_turns: list[tuple[float, float, int]] = []
    prev_end = 0.0
    for s, e, spk in compact_turns:
        if s - prev_end >= 0.9:
            g_start = int(prev_end * sr)
            g_end = int(s * sr)
            gap_clip = audio_data[g_start:g_end]
            if len(gap_clip) > 0:
                rms = float(np.sqrt(np.mean(gap_clip ** 2)))
                if rms >= 0.035:
                    enriched_turns.append((round(prev_end, 2), round(s, 2), -1))
        enriched_turns.append((s, e, spk))
        prev_end = max(prev_end, e)

    if total_duration - prev_end >= 0.9:
        gap_clip = audio_data[int(prev_end * sr) :]
        if len(gap_clip) > 0 and float(np.sqrt(np.mean(gap_clip ** 2))) >= 0.035:
            enriched_turns.append((round(prev_end, 2), round(total_duration, 2), -1))

    results: list[TranscriptSegment] = []
    history: list[str] = []
    total_turns = max(1, len(enriched_turns))

    for i, (start_t, end_t, spk_id) in enumerate(enriched_turns, start=1):
        if on_progress:
            pct = min(99, int((i - 1) * 100 / total_turns))
            on_progress(f"Transcribiendo turno {i}/{total_turns} ({pct}%)...")

        pad = 0.16
        s_idx = max(0, int((start_t - pad) * sr))
        e_idx = min(len(audio_data), int((end_t + pad) * sr))
        clip = audio_data[s_idx:e_idx].copy()
        if len(clip) < int(0.15 * sr):
            continue

        # Normalizar volumen de este turno individualmente para levantar voces lejanas
        peak = float(np.max(np.abs(clip)))
        if peak > 1e-4:
            clip = clip * (0.9 / peak)

        rolling_ctx = " ".join(history[-2:]).strip()
        turn_prompt = (f"{initial_prompt} {rolling_ctx}".strip())[-650:] if (initial_prompt or rolling_ctx) else None

        segs_gen, _ = model.transcribe(
            np.ascontiguousarray(clip, dtype=np.float32),
            language=None if language == "auto" else language,
            task="transcribe",
            beam_size=eff_beam,
            initial_prompt=turn_prompt,
            vad_filter=False,
            word_timestamps=False,
            condition_on_previous_text=False,
            repetition_penalty=1.1,
            no_repeat_ngram_size=3,
            temperature=(0.0, 0.2, 0.4),
            compression_ratio_threshold=2.0,
            log_prob_threshold=-1.6,
            no_speech_threshold=0.80,
        )

        text = " ".join((s.text or "").strip() for s in segs_gen).strip()
        if not text:
            continue

        history.append(text)
        spk_label = label_for(spk_id)

        if merge_consecutive and results and results[-1].speaker == spk_label and (start_t - results[-1].end) < 2.5:
            results[-1].end = round(max(results[-1].end, end_t), 2)
            results[-1].text = (results[-1].text + " " + text).strip()
        else:
            results.append(
                TranscriptSegment(
                    id=len(results) + 1,
                    start=round(start_t, 2),
                    end=round(end_t, 2),
                    text=text,
                    speaker=spk_label,
                    words=[],
                )
            )

    for idx, seg in enumerate(results, start=1):
        seg.id = idx

    meta = {
        "model_repo": repo,
        "device": device_used,
        "compute_type": compute_used,
        "beam_size": eff_beam,
        "language": language,
        "language_probability": 1.0,
        "duration": round(total_duration, 2),
        "mode": "per_turn_normalized",
        "turns_processed": len(enriched_turns),
    }
    return results, meta
