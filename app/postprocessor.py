"""Post-procesador dialectal híbrido para español de Argentina, Bolivia, Perú y Paraguay.
Soporta:
  - Modo offline (solo detección local de lunfardo/regionalismos con glosario).
  - Gemini API (google-genai SDK >= 3.8.0 via Interactions API, modelo gemini-helium).
  - OpenAI / API compatible (Groq, OpenRouter, etc.).
  - Ollama local (100% privado en tu máquina).
"""

from __future__ import annotations

import json
import re
from typing import Any, Callable

import httpx

from app.dialects import DIALECTS, build_llm_glossary_block, detect_glossary_matches
from app.transcriber import TranscriptSegment

SYSTEM_PROMPT = """Eres un lingüista y corrector profesional especializado en español hablado de Argentina (rioplatense, voseo, lunfardo e interior), Bolivia (andino/colla y oriental/camba), Perú (limeño, costeño y andino) y Paraguay (español paraguayo y jopará/guaraní).

Tu tarea es mejorar una transcripción automática hecha por Whisper sobre audios conversacionales (frecuentemente notas de voz de WhatsApp) SIN INVENTAR NADA.

REGLAS ESTRICTAS:
1. FIDELIDAD ABSOLUTA: Nunca inventes información, frases ni hechos que no estén respaldados fonéticamente por la transcripción original.
2. PRESERVA EL DIALECTO EN LA TRANSCRIPCIÓN CORREGIDA: Mantén el voseo ('vos sabés', 'decime'), el lunfardo, los peruanismos ('ya pe', 'causa', 'yapear'), bolivianismos ('nomás', 'chaki', 'trufi', 'puej') y el jopará paraguayo ('kape', 'pio', 'hína', 'kuri', 'oikoite', 'esperána'). Corrige únicamente errores fonéticos evidentes de Whisper y puntuación.
3. COHERENCIA DE LOCUTORES: Solo corrige el campo 'speaker' de un segmento si es claramente una continuación obvia o respuesta mal asignada por la diarización (por ejemplo, una pregunta y su respuesta inmediata en el mismo hablante). Conserva los mismos nombres de hablante recibidos.
4. COMPRENSIÓN: Además de devolver cada segmento corregido, entrega:
   - Un resumen claro en español estándar de lo conversado.
   - Una versión comprensible en español neutro/estándar (traduciendo lunfardo y jopará para que cualquier hispanohablante la entienda sin perder matices).
   - Una lista de modismos/lunfardo/guaranismos detectados con su país/región y significado en este contexto.
   - Una breve lista de las correcciones fonéticas más importantes aplicadas.

Devuelve ÚNICAMENTE un JSON válido con esta estructura exacta (sin texto adicional fuera del JSON):
{
  "segments": [
    {"id": 1, "speaker": "Hablante 1", "text": "texto corregido manteniendo dialecto"}
  ],
  "summary": "Resumen claro en 2 a 5 líneas de la conversación.",
  "neutral_version": "Versión en español estándar fácil de entender manteniendo turnos de hablante.",
  "slang_notes": [
    {"term": "expresión", "region": "Argentina/Bolivia/Perú/Paraguay", "meaning": "significado en contexto"}
  ],
  "corrections": [
    {"original": "fragmento erróneo de Whisper", "corrected": "fragmento corregido", "reason": "motivo breve"}
  ]
}"""


def _build_user_prompt(
    segments: list[TranscriptSegment],
    dialects: list[str],
    custom_context: str = "",
) -> str:
    codes = [c for c in dialects if c in DIALECTS] or ["AR", "BO", "PE", "PY"]
    country_names = ", ".join(DIALECTS[c].name for c in codes)
    glossary_block = build_llm_glossary_block(codes)

    payload_segments = [
        {
            "id": s.id,
            "start": s.start,
            "end": s.end,
            "speaker": s.speaker,
            "text": s.text,
        }
        for s in segments
    ]

    context_line = f"Contexto adicional del usuario: {custom_context.strip()}\n\n" if custom_context.strip() else ""
    return (
        f"Países/dialectos esperados en esta conversación: {country_names}.\n"
        f"{context_line}"
        f"Referencia dialectal:\n{glossary_block}\n\n"
        f"Transcripción cruda en JSON (mantén exactamente los mismos IDs de segmento):\n"
        f"{json.dumps(payload_segments, ensure_ascii=False, indent=2)}"
    )


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    text = raw_text.strip()
    # Remover bloque markdown ```json ... ``` si el modelo lo incluyó
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if fenced:
        text = fenced.group(1).strip()
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]
    return json.loads(text)


def _call_gemini(prompt: str, api_key: str, model_name: str) -> str:
    from google import genai

    client = genai.Client(api_key=api_key)
    interaction = client.interactions.create(
        model=model_name or "gemini-helium",
        system_instruction=SYSTEM_PROMPT,
        input=prompt,
        store=False,
    )
    if not interaction.output_text:
        raise RuntimeError("Gemini no devolvió texto en la respuesta.")
    return interaction.output_text


def _call_openai_compatible(
    prompt: str,
    api_key: str,
    model_name: str,
    base_url: str,
) -> str:
    url = base_url.rstrip("/") + "/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    body = {
        "model": model_name or "gpt-4o-mini",
        "temperature": 0.15,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
    }
    with httpx.Client(timeout=180.0) as client:
        resp = client.post(url, headers=headers, json=body)
        resp.raise_for_status()
        data = resp.json()
    return data["choices"][0]["message"]["content"]


def _call_ollama(prompt: str, model_name: str, ollama_url: str) -> str:
    url = ollama_url.rstrip("/") + "/api/chat"
    body = {
        "model": model_name or "llama3.1",
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.15},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
    }
    with httpx.Client(timeout=300.0) as client:
        resp = client.post(url, json=body)
        resp.raise_for_status()
        data = resp.json()
    return data["message"]["content"]


def postprocess_transcript(
    segments: list[TranscriptSegment],
    dialects: list[str],
    provider: str = "none",
    api_key: str = "",
    llm_model: str = "",
    base_url: str = "",
    custom_context: str = "",
    on_progress: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Aplica corrección dialectal y análisis de comprensión.

    Siempre devuelve:
      - corrected_segments: lista de dicts {id, start, end, speaker, text}
      - summary: resumen (vacío si provider == 'none')
      - neutral_version: versión español estándar (vacía si provider == 'none')
      - slang_notes: modismos detectados (offline o por LLM)
      - corrections: cambios realizados por el LLM
      - provider_used: proveedor utilizado
      - warning: mensaje no fatal si falló el LLM y se hizo fallback offline
    """
    base_segments = [
        {
            "id": s.id,
            "start": s.start,
            "end": s.end,
            "speaker": s.speaker,
            "text": s.text,
        }
        for s in segments
    ]

    full_text = " ".join(s["text"] for s in base_segments)
    offline_slang = detect_glossary_matches(full_text, dialects)

    if provider == "none" or not segments:
        return {
            "corrected_segments": base_segments,
            "summary": "",
            "neutral_version": "",
            "slang_notes": offline_slang,
            "corrections": [],
            "provider_used": "offline_glossary",
            "warning": None,
        }

    prompt = _build_user_prompt(segments, dialects, custom_context=custom_context)

    try:
        if provider == "gemini":
            if not api_key.strip():
                raise ValueError("Falta la API Key de Gemini.")
            model = llm_model.strip() or "gemini-helium"
            if on_progress:
                on_progress(f"Corrigiendo dialecto y lunfardo con Gemini ({model})...")
            raw_resp = _call_gemini(prompt, api_key.strip(), model)
            used = f"gemini:{model}"

        elif provider == "openai":
            if not api_key.strip():
                raise ValueError("Falta la API Key para el proveedor OpenAI/compatible.")
            model = llm_model.strip() or "gpt-4o-mini"
            endpoint = base_url.strip() or "https://api.openai.com/v1"
            if on_progress:
                on_progress(f"Corrigiendo dialecto y lunfardo con {model}...")
            raw_resp = _call_openai_compatible(prompt, api_key.strip(), model, endpoint)
            used = f"openai:{model}"

        elif provider == "ollama":
            model = llm_model.strip() or "llama3.1"
            endpoint = base_url.strip() or "http://localhost:11434"
            if on_progress:
                on_progress(f"Corrigiendo dialecto localmente con Ollama ({model})...")
            raw_resp = _call_ollama(prompt, model, endpoint)
            used = f"ollama:{model}"

        else:
            raise ValueError(f"Proveedor LLM desconocido: {provider}")

        parsed = _extract_json_object(raw_resp)

        # Mapear segmentos corregidos preservando siempre timestamps originales
        by_id = {
            int(item["id"]): item
            for item in parsed.get("segments", [])
            if isinstance(item, dict) and "id" in item
        }
        corrected_segments: list[dict[str, Any]] = []
        for orig in base_segments:
            upd = by_id.get(orig["id"])
            if upd:
                corrected_segments.append(
                    {
                        "id": orig["id"],
                        "start": orig["start"],
                        "end": orig["end"],
                        "speaker": str(upd.get("speaker") or orig["speaker"]).strip(),
                        "text": str(upd.get("text") or orig["text"]).strip(),
                    }
                )
            else:
                corrected_segments.append(dict(orig))

        # Combinar glosario del LLM con el detector offline
        llm_slang = parsed.get("slang_notes") or []
        merged_slang: list[dict[str, str]] = []
        seen_terms: set[str] = set()
        for item in llm_slang:
            if isinstance(item, dict) and item.get("term"):
                key = str(item["term"]).strip().lower()
                if key not in seen_terms:
                    seen_terms.add(key)
                    merged_slang.append(
                        {
                            "term": str(item.get("term", "")).strip(),
                            "region": str(item.get("region", "")).strip(),
                            "meaning": str(item.get("meaning", "")).strip(),
                        }
                    )
        for item in offline_slang:
            key = item["term"].lower()
            if not any(key in s or s in key for s in seen_terms):
                merged_slang.append(
                    {
                        "term": item["term"],
                        "region": item["region"],
                        "meaning": item["meaning"],
                    }
                )

        return {
            "corrected_segments": corrected_segments,
            "summary": str(parsed.get("summary") or "").strip(),
            "neutral_version": str(parsed.get("neutral_version") or "").strip(),
            "slang_notes": merged_slang,
            "corrections": parsed.get("corrections") or [],
            "provider_used": used,
            "warning": None,
        }

    except Exception as exc:
        return {
            "corrected_segments": base_segments,
            "summary": "",
            "neutral_version": "",
            "slang_notes": offline_slang,
            "corrections": [],
            "provider_used": "offline_glossary_fallback",
            "warning": f"No se pudo ejecutar la corrección LLM ({exc}). Se conservó la transcripción local y el glosario offline.",
        }
