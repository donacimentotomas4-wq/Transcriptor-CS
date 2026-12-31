"""Diarización local de locutores en CPU usando sherpa-onnx
(Pyannote Segmentation 3.0 ONNX + 3D-Speaker ERes2Net ONNX)
con alineación palabra por palabra sobre los timestamps de Whisper.
"""

from __future__ import annotations

import os
import tarfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import httpx
import numpy as np
import soundfile as sf

from app.paths import get_diarization_models_dir
from app.transcriber import TranscriptSegment, WordTiming

DIARIZATION_MODELS_DIR = get_diarization_models_dir()

SEG_ARCHIVE_URL = (
    "https://github.com/k2-fsa/sherpa-onnx/releases/download/"
    "speaker-segmentation-models/sherpa-onnx-pyannote-segmentation-3-0.tar.bz2"
)
EMB_MODEL_URL = (
    "https://github.com/k2-fsa/sherpa-onnx/releases/download/"
    "speaker-recongition-models/3dspeaker_speech_eres2net_base_sv_zh-cn_3dspeaker_16k.onnx"
)

SEG_MODEL_PATH = DIARIZATION_MODELS_DIR / "sherpa-onnx-pyannote-segmentation-3-0" / "model.onnx"
EMB_MODEL_PATH = DIARIZATION_MODELS_DIR / "3dspeaker_speech_eres2net_base_sv_zh-cn_3dspeaker_16k.onnx"

_DOWNLOAD_LOCK = threading.Lock()


@dataclass
class SpeakerTurn:
    start: float
    end: float
    speaker_id: int


def _download_file(url: str, dest: Path, label: str, on_progress: Callable[[str], None] | None) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    if on_progress:
        on_progress(f"Descargando {label} (solo la primera vez)...")
    with httpx.stream("GET", url, follow_redirects=True, timeout=180.0) as resp:
        resp.raise_for_status()
        total = int(resp.headers.get("content-length", "0") or 0)
        downloaded = 0
        with open(tmp, "wb") as f:
            for chunk in resp.iter_bytes(chunk_size=131072):
                f.write(chunk)
                downloaded += len(chunk)
                if on_progress and total > 0:
                    pct = min(100, int(downloaded * 100 / total))
                    on_progress(f"Descargando {label}... {pct}%")
    tmp.replace(dest)


def ensure_diarization_models(on_progress: Callable[[str], None] | None = None) -> tuple[Path, Path]:
    """Descarga automáticamente los modelos ONNX abiertos de diarización si no existen."""
    with _DOWNLOAD_LOCK:
        DIARIZATION_MODELS_DIR.mkdir(parents=True, exist_ok=True)

        if not SEG_MODEL_PATH.exists():
            archive_path = DIARIZATION_MODELS_DIR / "sherpa-onnx-pyannote-segmentation-3-0.tar.bz2"
            _download_file(SEG_ARCHIVE_URL, archive_path, "modelo de segmentación de voces (Pyannote ONNX)", on_progress)
            if on_progress:
                on_progress("Extrayendo modelo de segmentación...")
            with tarfile.open(archive_path, "r:bz2") as tar:
                tar.extractall(path=DIARIZATION_MODELS_DIR)
            archive_path.unlink(missing_ok=True)

        if not EMB_MODEL_PATH.exists():
            _download_file(EMB_MODEL_URL, EMB_MODEL_PATH, "modelo de huellas vocales (3D-Speaker ONNX)", on_progress)

    return SEG_MODEL_PATH, EMB_MODEL_PATH


def run_speaker_diarization(
    wav_path: Path,
    num_speakers: int = 0,
    cluster_threshold: float = 0.55,
    num_threads: int | None = None,
    on_progress: Callable[[str], None] | None = None,
) -> list[SpeakerTurn]:
    """Ejecuta diarización local en CPU usando sherpa-onnx.

    Args:
        wav_path: WAV PCM 16 kHz mono.
        num_speakers: 0 para detección automática, o número exacto (ej. 2) si se conoce.
        cluster_threshold: umbral de agrupamiento cuando num_speakers == 0 (0.45-0.65).
    """
    import sherpa_onnx

    seg_path, emb_path = ensure_diarization_models(on_progress=on_progress)

    if on_progress:
        mode = f"{num_speakers} locutores fijos" if num_speakers > 0 else "detección automática de locutores"
        on_progress(f"Identificando locutores en CPU ({mode})...")

    audio, sample_rate = sf.read(str(wav_path), dtype="float32")
    if audio.ndim > 1:
        audio = np.mean(audio, axis=1)
    audio = np.ascontiguousarray(audio, dtype=np.float32)

    eff_threads = int(num_threads) if num_threads else max(2, min(6, os.cpu_count() or 4))

    if num_speakers > 0:
        clustering_cfg = sherpa_onnx.FastClusteringConfig(num_clusters=int(num_speakers))
    else:
        clustering_cfg = sherpa_onnx.FastClusteringConfig(
            num_clusters=-1,
            threshold=float(cluster_threshold),
        )

    config = sherpa_onnx.OfflineSpeakerDiarizationConfig(
        segmentation=sherpa_onnx.OfflineSpeakerSegmentationModelConfig(
            pyannote=sherpa_onnx.OfflineSpeakerSegmentationPyannoteModelConfig(
                model=str(seg_path),
            ),
            num_threads=eff_threads,
            provider="cpu",
        ),
        embedding=sherpa_onnx.SpeakerEmbeddingExtractorConfig(
            model=str(emb_path),
            num_threads=eff_threads,
            provider="cpu",
        ),
        clustering=clustering_cfg,
        min_duration_on=0.25,
        min_duration_off=0.35,
    )

    if not config.validate():
        raise RuntimeError("La configuración de diarización sherpa-onnx no es válida.")

    sd = sherpa_onnx.OfflineSpeakerDiarization(config)
    if sample_rate != sd.sample_rate:
        raise RuntimeError(
            f"Frecuencia de muestreo incompatible para diarización: {sample_rate} Hz (esperado {sd.sample_rate} Hz)."
        )

    raw_segments = sd.process(audio).sort_by_start_time()
    turns: list[SpeakerTurn] = []
    for seg in raw_segments:
        turns.append(
            SpeakerTurn(
                start=round(float(seg.start), 3),
                end=round(float(seg.end), 3),
                speaker_id=int(seg.speaker),
            )
        )
    return turns


def _find_best_speaker(start: float, end: float, turns: list[SpeakerTurn]) -> int:
    """Encuentra el locutor con mayor solapamiento temporal o, en su defecto, el más cercano."""
    if not turns:
        return 0

    overlaps: dict[int, float] = {}
    for t in turns:
        ov = min(end, t.end) - max(start, t.start)
        if ov > 0:
            overlaps[t.speaker_id] = overlaps.get(t.speaker_id, 0.0) + ov

    if overlaps:
        return max(overlaps.items(), key=lambda item: item[1])[0]

    mid = (start + end) / 2.0
    nearest = min(turns, key=lambda t: min(abs(mid - t.start), abs(mid - t.end)))
    return nearest.speaker_id


def align_transcript_with_speakers(
    segments: list[TranscriptSegment],
    turns: list[SpeakerTurn],
    merge_consecutive: bool = True,
) -> list[TranscriptSegment]:
    """Asigna locutores a nivel de palabra (cuando hay word_timestamps) para capturar
    interrupciones o cambios de voz a mitad de una frase, y luego reagrupa en turnos limpios.
    """
    if not segments:
        return []
    if not turns:
        return segments

    # Normalizar IDs de locutores por orden de aparición (Hablante 1, Hablante 2, ...)
    speaker_order: dict[int, str] = {}

    def label_for(spk_id: int) -> str:
        if spk_id not in speaker_order:
            speaker_order[spk_id] = f"Hablante {len(speaker_order) + 1}"
        return speaker_order[spk_id]

    rebuilt: list[TranscriptSegment] = []

    for seg in segments:
        if seg.words:
            # Asignar locutor a cada palabra
            word_speakers: list[int] = [
                _find_best_speaker(w.start, w.end, turns) for w in seg.words
            ]
            # Suavizado ligero: evitar saltos espurios de 1 sola palabra rodeada por el mismo hablante
            if len(word_speakers) >= 3:
                for i in range(1, len(word_speakers) - 1):
                    if word_speakers[i - 1] == word_speakers[i + 1] != word_speakers[i]:
                        gap_prev = seg.words[i].start - seg.words[i - 1].end
                        gap_next = seg.words[i + 1].start - seg.words[i].end
                        if gap_prev < 0.35 and gap_next < 0.35:
                            word_speakers[i] = word_speakers[i - 1]

            # Agrupar palabras contiguas del mismo locutor dentro del segmento
            cur_spk = word_speakers[0]
            cur_words: list[WordTiming] = [seg.words[0]]
            for w, spk in zip(seg.words[1:], word_speakers[1:]):
                if spk == cur_spk:
                    cur_words.append(w)
                else:
                    text = "".join(cw.word for cw in cur_words).strip()
                    if text:
                        rebuilt.append(
                            TranscriptSegment(
                                id=len(rebuilt) + 1,
                                start=round(cur_words[0].start, 2),
                                end=round(cur_words[-1].end, 2),
                                text=text,
                                speaker=label_for(cur_spk),
                                words=cur_words,
                            )
                        )
                    cur_spk = spk
                    cur_words = [w]

            text = "".join(cw.word for cw in cur_words).strip()
            if text:
                rebuilt.append(
                    TranscriptSegment(
                        id=len(rebuilt) + 1,
                        start=round(cur_words[0].start, 2),
                        end=round(cur_words[-1].end, 2),
                        text=text,
                        speaker=label_for(cur_spk),
                        words=cur_words,
                    )
                )
        else:
            spk = _find_best_speaker(seg.start, seg.end, turns)
            rebuilt.append(
                TranscriptSegment(
                    id=len(rebuilt) + 1,
                    start=seg.start,
                    end=seg.end,
                    text=seg.text,
                    speaker=label_for(spk),
                    words=[],
                )
            )

    if not merge_consecutive or len(rebuilt) <= 1:
        return rebuilt

    merged: list[TranscriptSegment] = [rebuilt[0]]
    for seg in rebuilt[1:]:
        prev = merged[-1]
        pause = seg.start - prev.end
        # Unir intervenciones seguidas del mismo hablante si la pausa es razonable (< 3.5 s)
        if seg.speaker == prev.speaker and pause < 3.5:
            prev.end = seg.end
            prev.text = (prev.text + " " + seg.text).strip()
            prev.words.extend(seg.words)
        else:
            seg.id = len(merged) + 1
            merged.append(seg)

    for idx, seg in enumerate(merged, start=1):
        seg.id = idx

    return merged
