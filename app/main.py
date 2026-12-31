"""Backend FastAPI local para Transcriptor Cono Sur & Andino (AR / BO / PE / PY)."""

from __future__ import annotations

import os
import shutil
import threading
import time
import uuid
from dataclasses import asdict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.audio_prep import preprocess_audio
from app.dialects import DIALECTS, build_whisper_initial_prompt
from app.diarizer import align_transcript_with_speakers, run_speaker_diarization
from app.exporter import export_json, export_srt, export_txt, export_vtt
from app.hardware import detect_hardware_profile, get_model_ram_warning, hardware_to_dict
from app.paths import cleanup_old_jobs, get_jobs_dir, get_web_dir, is_frozen
from app.postprocessor import postprocess_transcript
from app.transcriber import (
    MODEL_PRESETS,
    TranscriptSegment,
    transcribe_audio,
    transcribe_by_speaker_turns,
)
from app.updater import (
    check_github_update,
    download_installer,
    get_github_repo,
    launch_installer_and_shutdown,
    set_github_repo,
)
from app.version import APP_VERSION

WEB_DIR = get_web_dir()
WORK_DIR = get_jobs_dir()
cleanup_old_jobs(max_age_days=7)

app = FastAPI(title="Transcriptor Cono Sur & Andino", version=APP_VERSION)
app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")

JOBS: dict[str, dict[str, Any]] = {}
JOBS_LOCK = threading.Lock()

UPDATE_STATE: dict[str, Any] = {
    "status": "idle",
    "progress": 0,
    "message": "",
    "error": None,
}
UPDATE_LOCK = threading.Lock()
_SHUTDOWN_CALLBACK = None


def set_shutdown_callback(cb) -> None:
    global _SHUTDOWN_CALLBACK
    _SHUTDOWN_CALLBACK = cb


def _update_job(job_id: str, **kwargs: Any) -> None:
    with JOBS_LOCK:
        if job_id in JOBS:
            JOBS[job_id].update(kwargs)


def _run_pipeline_job(
    job_id: str,
    input_path: Path,
    job_dir: Path,
    options: dict[str, Any],
) -> None:
    t0 = time.time()
    warnings: list[str] = []

    def report(msg: str, pct: int | None = None) -> None:
        patch: dict[str, Any] = {"message": msg}
        if pct is not None:
            patch["progress"] = pct
        _update_job(job_id, **patch)

    try:
        _update_job(job_id, status="running", progress=5, message="Detectando hardware e iniciando pipeline...")
        hw = detect_hardware_profile()
        ram_warn = get_model_ram_warning(options["model_key"], hw)
        if ram_warn:
            warnings.append(ram_warn)

        # 1. Pre-procesamiento de audio
        wav_path = job_dir / "processed_16k_mono.wav"
        prep_meta = preprocess_audio(
            input_path=input_path,
            output_wav_path=wav_path,
            enhance_whatsapp=bool(options["enhance_whatsapp"]),
            on_progress=lambda m: report(m, 12),
        )

        # 2. Prompt dialectal inicial
        dialects: list[str] = options["dialects"]
        initial_prompt = build_whisper_initial_prompt(
            selected_codes=dialects,
            custom_context=options["custom_context"],
            custom_terms=options["custom_terms"],
        )

        # 3 y 4. Transcripción + Diarización local en CPU
        per_turn_mode = bool(options.get("per_turn_mode", True)) and bool(options["enable_diarization"])
        turns = []
        used_per_turn = False

        if per_turn_mode:
            report("Identificando turnos de locutores antes de transcribir...", 18)
            try:
                turns = run_speaker_diarization(
                    wav_path=wav_path,
                    num_speakers=int(options["num_speakers"]),
                    cluster_threshold=float(options.get("cluster_threshold", 0.55)),
                    num_threads=hw.recommended_diarizer_threads,
                    on_progress=lambda m: report(m, 25),
                )
            except Exception as exc:
                warnings.append(
                    f"La diarización previa falló ({exc}). Se usará transcripción continua."
                )
                turns = []

        if per_turn_mode and turns:
            used_per_turn = True
            report(f"Transcribiendo {len(turns)} turnos de voz normalizados individualmente...", 32)

            def on_turn_progress(msg: str) -> None:
                pct = 35
                if "%" in msg:
                    try:
                        num = int(msg.split("%")[0].split("(")[-1])
                        pct = 32 + int(num * 0.52)
                    except ValueError:
                        pct = 55
                report(msg, pct)

            segments, asr_meta = transcribe_by_speaker_turns(
                wav_path=wav_path,
                turns=turns,
                model_key=options["model_key"],
                custom_repo=options["custom_repo"],
                initial_prompt=initial_prompt,
                language="es",
                beam_size=hw.recommended_beam_size,
                merge_consecutive=bool(options["merge_speakers"]),
                hw=hw,
                on_progress=on_turn_progress,
            )
        else:
            report("Preparando motor de transcripción...", 18)

            def on_asr_progress(msg: str) -> None:
                pct = 20
                if "%" in msg:
                    try:
                        num = int(msg.split("%")[0].split()[-1])
                        pct = 20 + int(num * 0.45)
                    except ValueError:
                        pct = 35
                report(msg, pct)

            segments, asr_meta = transcribe_audio(
                wav_path=wav_path,
                model_key=options["model_key"],
                custom_repo=options["custom_repo"],
                initial_prompt=initial_prompt,
                language="es",
                beam_size=hw.recommended_beam_size,
                vad_filter=True,
                hw=hw,
                on_progress=on_asr_progress,
            )

            if options["enable_diarization"] and segments and not used_per_turn:
                report("Iniciando identificación de locutores en CPU...", 68)
                try:
                    turns = run_speaker_diarization(
                        wav_path=wav_path,
                        num_speakers=int(options["num_speakers"]),
                        cluster_threshold=float(options.get("cluster_threshold", 0.55)),
                        num_threads=hw.recommended_diarizer_threads,
                        on_progress=lambda m: report(m, 75),
                    )
                    segments = align_transcript_with_speakers(
                        segments=segments,
                        turns=turns,
                        merge_consecutive=bool(options["merge_speakers"]),
                    )
                except Exception as exc:
                    warnings.append(
                        f"La diarización de locutores falló ({exc}). Se devolvió el texto sin separar voces."
                    )

        raw_segments_dict = [
            {
                "id": s.id,
                "start": s.start,
                "end": s.end,
                "speaker": s.speaker,
                "text": s.text,
            }
            for s in segments
        ]

        # 5. Post-procesamiento dialectal y glosario (híbrido u offline)
        report("Analizando dialecto, lunfardo y glosario...", 88)
        post = postprocess_transcript(
            segments=segments,
            dialects=dialects,
            provider=options["llm_provider"],
            api_key=options["llm_api_key"],
            llm_model=options["llm_model"],
            base_url=options["llm_base_url"],
            custom_context=options["custom_context"],
            on_progress=lambda m: report(m, 92),
        )
        if post.get("warning"):
            warnings.append(str(post["warning"]))

        speakers = list(
            dict.fromkeys(
                s["speaker"] for s in post["corrected_segments"] if s.get("speaker")
            )
        )

        elapsed = round(time.time() - t0, 1)
        result_payload = {
            "job_id": job_id,
            "filename": options["filename"],
            "elapsed_sec": elapsed,
            "audio_meta": prep_meta,
            "asr_meta": asr_meta,
            "dialects": dialects,
            "initial_prompt_used": initial_prompt,
            "speakers": speakers,
            "raw_segments": raw_segments_dict,
            "corrected_segments": post["corrected_segments"],
            "summary": post["summary"],
            "neutral_version": post["neutral_version"],
            "slang_notes": post["slang_notes"],
            "corrections": post["corrections"],
            "provider_used": post["provider_used"],
            "warnings": warnings,
        }

        _update_job(
            job_id,
            status="completed",
            progress=100,
            message=f"Listo en {elapsed} s",
            result=result_payload,
            wav_path=str(wav_path),
        )

    except Exception as exc:
        _update_job(
            job_id,
            status="error",
            progress=100,
            message=f"Error: {exc}",
            error=str(exc),
        )


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@app.get("/api/config")
def get_config() -> dict[str, Any]:
    hw = detect_hardware_profile()
    return {
        "version": APP_VERSION,
        "is_frozen": is_frozen(),
        "github_repo": get_github_repo(),
        "hardware": hardware_to_dict(hw),
        "dialects": [
            {
                "code": d.code,
                "name": d.name,
                "short_desc": d.short_desc,
                "sample_terms": d.whisper_prompt_terms[:8],
            }
            for d in DIALECTS.values()
        ],
        "models": [
            {"key": k, **v} for k, v in MODEL_PRESETS.items()
        ],
        "cpu_threads": hw.cpu_threads,
    }


class CheckUpdateRequest(BaseModel):
    repo: str = ""
    save_repo: bool = True


@app.post("/api/updates/check")
def api_check_update(payload: CheckUpdateRequest) -> dict[str, Any]:
    try:
        repo = payload.repo.strip()
        if repo and payload.save_repo:
            repo = set_github_repo(repo)
        return check_github_update(repo)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


class DownloadUpdateRequest(BaseModel):
    asset_url: str
    asset_name: str = "TranscriptorConoSur_Setup.exe"
    expected_sha256: str = ""


@app.post("/api/updates/download")
def api_download_update(payload: DownloadUpdateRequest) -> dict[str, Any]:
    if not payload.asset_url.startswith("https://"):
        raise HTTPException(status_code=400, detail="URL de descarga inválida (debe ser HTTPS).")

    with UPDATE_LOCK:
        if UPDATE_STATE["status"] in ("downloading", "installing"):
            return dict(UPDATE_STATE)
        UPDATE_STATE.update(
            {
                "status": "downloading",
                "progress": 1,
                "message": "Iniciando descarga desde GitHub Releases...",
                "error": None,
            }
        )

    def _worker() -> None:
        try:
            def on_prog(pct: int, msg: str) -> None:
                with UPDATE_LOCK:
                    UPDATE_STATE.update({"progress": pct, "message": msg})

            installer_path = download_installer(
                download_url=payload.asset_url,
                filename=payload.asset_name,
                expected_sha256=payload.expected_sha256,
                on_progress=on_prog,
            )
            with UPDATE_LOCK:
                UPDATE_STATE.update(
                    {
                        "status": "installing",
                        "progress": 100,
                        "message": "Instalador listo. Cerrando esta ventana para actualizar...",
                    }
                )
            launch_installer_and_shutdown(installer_path, shutdown_callback=_SHUTDOWN_CALLBACK)
        except Exception as exc:
            with UPDATE_LOCK:
                UPDATE_STATE.update(
                    {
                        "status": "error",
                        "message": f"Error al actualizar: {exc}",
                        "error": str(exc),
                    }
                )

    threading.Thread(target=_worker, daemon=True).start()
    return {"started": True}


@app.get("/api/updates/status")
def api_update_status() -> dict[str, Any]:
    with UPDATE_LOCK:
        return dict(UPDATE_STATE)


@app.post("/api/transcribe")
async def create_transcription_job(
    file: UploadFile = File(...),
    dialects: str = Form("AR,BO,PE,PY"),
    model_key: str = Form("latam-turbo"),
    custom_repo: str = Form(""),
    enhance_whatsapp: bool = Form(True),
    enable_diarization: bool = Form(True),
    per_turn_mode: bool = Form(True),
    num_speakers: int = Form(0),
    merge_speakers: bool = Form(True),
    custom_context: str = Form(""),
    custom_terms: str = Form(""),
    llm_provider: str = Form("none"),
    llm_api_key: str = Form(""),
    llm_model: str = Form(""),
    llm_base_url: str = Form(""),
) -> dict[str, str]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Debes subir un archivo de audio.")

    job_id = uuid.uuid4().hex[:12]
    job_dir = WORK_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    safe_name = Path(file.filename).name
    input_path = job_dir / f"input_{safe_name}"
    with open(input_path, "wb") as out:
        shutil.copyfileobj(file.file, out)

    selected_dialects = [
        c.strip().upper()
        for c in dialects.split(",")
        if c.strip().upper() in DIALECTS
    ] or ["AR", "BO", "PE", "PY"]

    options = {
        "filename": safe_name,
        "dialects": selected_dialects,
        "model_key": model_key,
        "custom_repo": custom_repo,
        "enhance_whatsapp": enhance_whatsapp,
        "enable_diarization": enable_diarization,
        "per_turn_mode": per_turn_mode,
        "num_speakers": max(0, min(12, num_speakers)),
        "merge_speakers": merge_speakers,
        "custom_context": custom_context,
        "custom_terms": custom_terms,
        "llm_provider": llm_provider,
        "llm_api_key": llm_api_key,
        "llm_model": llm_model,
        "llm_base_url": llm_base_url,
    }

    with JOBS_LOCK:
        JOBS[job_id] = {
            "job_id": job_id,
            "status": "queued",
            "progress": 0,
            "message": "En cola...",
            "result": None,
            "error": None,
            "wav_path": None,
        }

    thread = threading.Thread(
        target=_run_pipeline_job,
        args=(job_id, input_path, job_dir, options),
        daemon=True,
    )
    thread.start()
    return {"job_id": job_id}


@app.get("/api/jobs/{job_id}")
def get_job_status(job_id: str) -> dict[str, Any]:
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Trabajo no encontrado.")
        return {
            "job_id": job["job_id"],
            "status": job["status"],
            "progress": job["progress"],
            "message": job["message"],
            "error": job["error"],
            "result": job["result"],
        }


@app.get("/api/jobs/{job_id}/audio")
def get_job_audio(job_id: str) -> FileResponse:
    with JOBS_LOCK:
        job = JOBS.get(job_id)
    if not job or not job.get("wav_path"):
        raise HTTPException(status_code=404, detail="Audio procesado no disponible.")
    wav_path = Path(job["wav_path"])
    if not wav_path.exists():
        raise HTTPException(status_code=404, detail="Archivo de audio no encontrado.")
    return FileResponse(wav_path, media_type="audio/wav", filename=f"{job_id}.wav")


class RenameSpeakersRequest(BaseModel):
    mapping: dict[str, str]


@app.post("/api/jobs/{job_id}/rename-speakers")
def rename_speakers(job_id: str, payload: RenameSpeakersRequest) -> dict[str, Any]:
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job or not job.get("result"):
            raise HTTPException(status_code=404, detail="Transcripción no encontrada.")
        res = job["result"]
        clean_map = {k: v.strip() for k, v in payload.mapping.items() if v.strip()}

        for seg in res["raw_segments"]:
            if seg["speaker"] in clean_map:
                seg["speaker"] = clean_map[seg["speaker"]]
        for seg in res["corrected_segments"]:
            if seg["speaker"] in clean_map:
                seg["speaker"] = clean_map[seg["speaker"]]

        res["speakers"] = list(
            dict.fromkeys(s["speaker"] for s in res["corrected_segments"] if s.get("speaker"))
        )
        return res


class ReprocessLLMRequest(BaseModel):
    dialects: list[str] | None = None
    llm_provider: str = "gemini"
    llm_api_key: str = ""
    llm_model: str = ""
    llm_base_url: str = ""
    custom_context: str = ""


@app.post("/api/jobs/{job_id}/reprocess-llm")
def reprocess_with_llm(job_id: str, payload: ReprocessLLMRequest) -> dict[str, Any]:
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job or not job.get("result"):
            raise HTTPException(status_code=404, detail="Transcripción no encontrada.")
        res = job["result"]
        raw_segs = [
            TranscriptSegment(
                id=int(s["id"]),
                start=float(s["start"]),
                end=float(s["end"]),
                speaker=str(s["speaker"]),
                text=str(s["text"]),
            )
            for s in res["raw_segments"]
        ]
        dialects = payload.dialects or res["dialects"]

    post = postprocess_transcript(
        segments=raw_segs,
        dialects=dialects,
        provider=payload.llm_provider,
        api_key=payload.llm_api_key,
        llm_model=payload.llm_model,
        base_url=payload.llm_base_url,
        custom_context=payload.custom_context,
    )

    with JOBS_LOCK:
        res = JOBS[job_id]["result"]
        res["corrected_segments"] = post["corrected_segments"]
        res["summary"] = post["summary"]
        res["neutral_version"] = post["neutral_version"]
        res["slang_notes"] = post["slang_notes"]
        res["corrections"] = post["corrections"]
        res["provider_used"] = post["provider_used"]
        res["speakers"] = list(
            dict.fromkeys(s["speaker"] for s in res["corrected_segments"] if s.get("speaker"))
        )
        if post.get("warning"):
            res["warnings"] = list(dict.fromkeys(res.get("warnings", []) + [post["warning"]]))
        return res


@app.get("/api/jobs/{job_id}/export/{fmt}")
def export_job(
    job_id: str,
    fmt: str,
    variant: str = Query("corrected", pattern="^(corrected|raw)$"),
) -> Response:
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job or not job.get("result"):
            raise HTTPException(status_code=404, detail="Transcripción no encontrada.")
        res = job["result"]

    segments = res["corrected_segments"] if variant == "corrected" else res["raw_segments"]
    stem = Path(res["filename"]).stem

    fmt_lower = fmt.lower()
    if fmt_lower == "txt":
        content = export_txt(segments, include_timestamps=True)
        media_type = "text/plain; charset=utf-8"
        ext = "txt"
    elif fmt_lower == "srt":
        content = export_srt(segments)
        media_type = "application/x-subrip; charset=utf-8"
        ext = "srt"
    elif fmt_lower == "vtt":
        content = export_vtt(segments)
        media_type = "text/vtt; charset=utf-8"
        ext = "vtt"
    elif fmt_lower == "json":
        content = export_json(res)
        media_type = "application/json; charset=utf-8"
        ext = "json"
    else:
        raise HTTPException(status_code=400, detail="Formato no soportado (usa txt, srt, vtt o json).")

    return PlainTextResponse(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{stem}_{variant}.{ext}"'},
    )
