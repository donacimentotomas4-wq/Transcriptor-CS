"""Utilidades de exportación de transcripciones a TXT, SRT, VTT y JSON."""

from __future__ import annotations

import json
from typing import Any


def format_timestamp_mmss(seconds: float) -> str:
    total = max(0, int(seconds))
    hrs, rem = divmod(total, 3600)
    mins, secs = divmod(rem, 60)
    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def format_timestamp_srt(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hrs, rem = divmod(ms_total, 3600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def format_timestamp_vtt(seconds: float) -> str:
    return format_timestamp_srt(seconds).replace(",", ".")


def export_txt(segments: list[dict[str, Any]], include_timestamps: bool = True) -> str:
    lines: list[str] = []
    for seg in segments:
        spk = seg.get("speaker") or "Hablante 1"
        txt = (seg.get("text") or "").strip()
        if include_timestamps:
            ts = format_timestamp_mmss(float(seg.get("start", 0)))
            lines.append(f"[{ts}] {spk}: {txt}")
        else:
            lines.append(f"{spk}: {txt}")
    return "\n".join(lines) + "\n"


def export_srt(segments: list[dict[str, Any]]) -> str:
    blocks: list[str] = []
    for idx, seg in enumerate(segments, start=1):
        start = format_timestamp_srt(float(seg.get("start", 0)))
        end = format_timestamp_srt(float(seg.get("end", 0)))
        spk = seg.get("speaker") or "Hablante 1"
        txt = (seg.get("text") or "").strip()
        blocks.append(f"{idx}\n{start} --> {end}\n{spk}: {txt}")
    return "\n\n".join(blocks) + "\n"


def export_vtt(segments: list[dict[str, Any]]) -> str:
    blocks: list[str] = ["WEBVTT"]
    for seg in segments:
        start = format_timestamp_vtt(float(seg.get("start", 0)))
        end = format_timestamp_vtt(float(seg.get("end", 0)))
        spk = seg.get("speaker") or "Hablante 1"
        txt = (seg.get("text") or "").strip()
        blocks.append(f"{start} --> {end}\n{spk}: {txt}")
    return "\n\n".join(blocks) + "\n"


def export_json(result_payload: dict[str, Any]) -> str:
    return json.dumps(result_payload, ensure_ascii=False, indent=2)
