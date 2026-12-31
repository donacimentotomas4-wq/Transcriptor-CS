"""Perfiles dialectales, glosarios y prompts optimizados para español de
Argentina, Bolivia, Perú y Paraguay (incluyendo lunfardo, regionalismos y jopará).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DialectProfile:
    code: str
    name: str
    flag: str
    short_desc: str
    whisper_prompt_terms: list[str]
    glossary: dict[str, str]
    phonetic_pitfalls: list[str]


DIALECTS: dict[str, DialectProfile] = {
    "AR": DialectProfile(
        code="AR",
        name="Argentina",
        flag="AR",
        short_desc="Rioplatense, voseo, lunfardo e interior (NOA / Córdoba)",
        whisper_prompt_terms=[
            "che", "boludo", "boluda", "pibe", "piba", "chabón", "mina", "flaco",
            "laburo", "laburar", "guita", "mango", "bondi", "subte", "quilombo",
            "chamuyo", "chamuyar", "bardo", "bardear", "flashear", "posta", "re",
            "copado", "bajón", "garpar", "morfar", "escabio", "birra", "fernet",
            "pucho", "trucho", "piola", "careta", "ortiva", "dale", "joya",
            "de una", "al pedo", "qué onda", "vos sabés", "decime", "vení",
            "fijate", "culiado", "chango", "chamigo",
        ],
        glossary={
            "laburo / laburar": "trabajo / trabajar",
            "guita / mango": "dinero / peso",
            "bondi": "colectivo / autobús",
            "quilombo": "lío, desorden o problema grande",
            "chamuyo / chamuyar": "palabrería para convencer o seducir",
            "bardo / bardear": "problema, pelea / molestar o provocar",
            "flashear": "imaginar algo exagerado o equivocado / sorprenderse",
            "posta": "en serio, de verdad",
            "re": "muy, muchísimo (intensificador)",
            "copado / piola": "muy bueno, agradable",
            "bajón": "desánimo, mala noticia o hambre repentina",
            "garpar": "pagar / valer la pena",
            "morfar": "comer",
            "escabio / birra": "bebida alcohólica / cerveza",
            "trucho": "falso, de mala calidad o ilegal",
            "pucho": "cigarrillo",
            "careta": "persona hipócrita o demasiado formal",
            "ortiva": "persona molesta, aguafiestas o delatora",
            "joya / de una": "excelente / por supuesto, trato hecho",
            "al pedo": "en vano, sin sentido o sin hacer nada",
            "qué onda": "¿qué tal? / ¿qué pasa?",
            "boludo / pibe / chabón": "vocativos coloquiales (amigo, chico, tipo)",
            "chango / culiado": "chico (NOA) / vocativo coloquial (Córdoba/interior)",
        },
        phonetic_pitfalls=[
            "Respetar el voseo argentino ('vos sabés', 'tenés', 'vení', 'decime', 'fijate') y no cambiarlo a tuteo ('tú sabes').",
            "Whisper suele transcribir 'laburo/laburar' como 'la burra/elaborar', 'boludo' como 'voludo', 'posta' como 'puerta/costa', 'bondi' como 'donde/bundi', 'quilombo' como 'kilombo', 'garpar' como 'carpar'.",
            "Mantener aspiración de 's' reconstruida correctamente según el contexto sin inventar palabras.",
        ],
    ),
    "BO": DialectProfile(
        code="BO",
        name="Bolivia",
        flag="BO",
        short_desc="Andino (La Paz / Cochabamba / Oruro) y Oriental (Santa Cruz / Tarija)",
        whisper_prompt_terms=[
            "chango", "changa", "pues", "puej", "nomás", "yapa", "churo", "chura",
            "opa", "yesca", "pelado", "pelada", "camba", "colla", "macana",
            "macanudo", "chipado", "farra", "chaki", "chaqui", "wawa", "guagua",
            "trufi", "micro", "casera", "caserita", "pichanga", "al tiro",
            "ya nomás", "choquito", "cumpa", "salteña", "llajua", "pitear",
            "trancar", "pariente", "chupar", "a lo bien",
        ],
        glossary={
            "chango / changa": "chico / chica, joven",
            "pelado / pelada": "novio/a o joven (especialmente en Santa Cruz)",
            "yapa": "porción extra que se regala al comprar",
            "churo / chura": "bonito, lindo, excelente (muy usado en Tarija y sur)",
            "opa": "tonto, distraído o ingenuo",
            "yesca": "sin dinero",
            "macana / qué macana": "problema, lástima o contratiempo",
            "chipado": "enredado, confundido o embrollado",
            "chaki / chaqui": "resaca después de beber alcohol",
            "farra": "fiesta, salida nocturna",
            "trufi": "transporte público compartido con ruta fija",
            "casera / caserita": "vendedora o compradora habitual en el mercado",
            "wawa / guagua": "bebé o niño pequeño",
            "pitear": "protestar, quejarse o reclamar",
            "nomás / ya nomás": "solamente / de una vez, ahora mismo",
            "puej / pues": "muletilla enfática muy común al final de la frase",
            "al tiro": "inmediatamente, enseguida",
            "cumpa": "compadre, amigo cercano",
            "llajua": "salsa picante tradicional boliviana",
        },
        phonetic_pitfalls=[
            "Whisper suele transcribir 'puej' como 'pues/puede', 'trufi' como 'trophy/trufa', 'chaki/chaqui' como 'chucky/chaqueta', 'yapa' como 'llapa/ya para', 'cumpa' como 'compra', 'wawa' como 'guagua/baba'.",
            "Conservar 'nomás' y 'pues' cuando forman parte natural de la expresión ('pasá nomás', 'ya pues').",
        ],
    ),
    "PE": DialectProfile(
        code="PE",
        name="Perú",
        flag="PE",
        short_desc="Limeño, costeño, andino y jerga peruana cotidiana",
        whisper_prompt_terms=[
            "causa", "pata", "pe", "pues", "chamba", "chambear", "jato", "yapa",
            "chibolo", "chibola", "paja", "chévere", "bacán", "palta", "roche",
            "paltear", "floro", "florear", "choro", "tombo", "chifa", "pichanga",
            "chela", "tono", "juerga", "chongo", "piña", "asado", "misio",
            "aguja", "luca", "combi", "mototaxi", "al toque", "ya pe",
            "a la firme", "firme", "broder", "mano", "chochera", "cachuelo",
            "yapear", "Yape", "plinear", "Plin", "chotear", "caleta", "manyas",
            "manyar", "alucina",
        ],
        glossary={
            "causa / pata / broder / mano": "amigo cercano, compañero",
            "pe / ya pe": "apócope de 'pues' ('ya pues', 'sí pues')",
            "chamba / chambear": "trabajo / trabajar",
            "jato": "casa, hogar",
            "chibolo / chibola": "niño, adolescente o persona joven",
            "palta / roche": "vergüenza, bochorno o problema",
            "paltear": "avergonzarse, ponerse nervioso o confundirse",
            "floro / florear": "excusa, cuento o charla para convencer",
            "al toque": "rápido, de inmediato",
            "a la firme / firme": "en serio, de verdad",
            "misio / aguja": "sin dinero",
            "luca": "un sol (moneda peruana) o mil en contextos específicos",
            "chela / tono": "cerveza / fiesta",
            "piña": "mala suerte",
            "asado": "enojado, molesto",
            "choro / tombo": "ladrón / policía",
            "cachuelo": "trabajo temporal o extra",
            "yapear / plinear": "transferir dinero por Yape o Plin",
            "chotear": "rechazar o ignorar a alguien",
            "caleta": "discreto, secreto o escondido",
            "manyar / manyas": "entender, conocer o darse cuenta ('¿entiendes?')",
            "paja / bacán": "genial, muy bueno",
            "pichanga": "partido informal de fútbol",
        },
        phonetic_pitfalls=[
            "Whisper suele transcribir 'ya pe' como 'ya ve/yape', 'yapear' como 'llapear/tapear', 'jato' como 'gato/rato', 'manyas' como 'mañas', 'roche' como 'coche/noche', 'palta' como 'falta', 'chibolo' como 'chivolo/símbolo', 'misio' como 'misión/vicio'.",
            "Distinguir 'Yape' (billetera digital) de 'ya pe' (muletilla 'ya pues') por contexto.",
        ],
    ),
    "PY": DialectProfile(
        code="PY",
        name="Paraguay",
        flag="PY",
        short_desc="Español paraguayo y jopará (mezcla cotidiana con guaraní)",
        whisper_prompt_terms=[
            "kp", "kape", "mba'éichapa", "mba'e", "ndera", "nderakore", "mbore",
            "cháke", "ha upei", "oiko", "oikoite", "purete", "iporã", "porã",
            "vai", "che", "vos", "venína", "esperána", "decímena", "pio",
            "ko", "nio", "katu", "hína", "kuri", "tereré", "chipa", "cocido",
            "ka'u", "vyro", "vyresa", "argel", "mbarete", "ñembo", "sogue",
            "pirapire", "kachiãi", "tavy", "jey", "anga", "tranqui", "tranquilo pa",
            "motobolt", "colectivo", "lomito",
        ],
        glossary={
            "kp / kape": "amigo, compañero (de 'kape')",
            "mba'éichapa": "¿cómo estás? / ¿qué tal? (guaraní)",
            "ha upei": "¿y después? / ¿qué tal? / ¿qué pasó?",
            "oiko / oikoite": "sirve, está bien / está buenísimo, excelente",
            "purete": "genial, espectacular",
            "pio": "partícula interrogativa ('¿en serio pio?', '¿qué pio?')",
            "na (sufijo)": "suavizador de pedido ('venína', 'esperána', 'decímena')",
            "ko / nio / ningo": "partículas enfáticas ('sí ko', 'así nio es')",
            "hína": "marca acción en progreso ('estoy llegando hína')",
            "kuri": "marca pasado reciente ('vino kuri ayer')",
            "ndera / nderakore": "exclamación de asombro, susto o enojo",
            "mbore": "expresión vulgar de rechazo o negación ('ni loco', 'qué va')",
            "cháke": "¡cuidado! / ¡ojo!",
            "argel": "antipático, aburrido o pesado",
            "vyro / vyresa": "tonto / tontería, cosa sin importancia",
            "ñembo": "hacerse el... / fingir ser algo ('ñembo vivo')",
            "sogue": "sin dinero",
            "pirapire": "dinero",
            "ka'u": "borracho / beber alcohol",
            "mbarete": "fuerte, poderoso o con influencia",
            "kachiãi": "chistoso, desordenado o informal",
            "anga": "pobrecito / expresión de empatía",
            "jey": "otra vez, de nuevo",
        },
        phonetic_pitfalls=[
            "El jopará mezcla guaraní y español en la misma oración. Whisper suele deformar partículas guaraníes: 'pio' -> 'pío/tío/frío', 'hína' -> 'china/ina', 'kuri' -> 'curry/curi', 'kape/kp' -> 'café/cape', 'oikoite' -> 'hoy coite/oicoite', 'ndera' -> 'entera/de era', 'argel' -> 'ángel', 'sogue' -> 'soga/sobe', 'vyresa' -> 'belleza/pereza', 'ñembo' -> 'miembro/tiempo', 'ha upei' -> 'a ver/aupei', 'mba'éichapa' -> 'va y chapa/maichapa'.",
            "Respetar sufijos paraguayos como '-na' ('esperána', 'venína', 'mirána') y el uso del voseo paraguayo.",
        ],
    ),
}


def build_whisper_initial_prompt(
    selected_codes: list[str],
    custom_context: str = "",
    custom_terms: str = "",
) -> str:
    """Construye un initial_prompt compacto (Whisper prioriza los últimos ~224 tokens)
    orientado a los dialectos seleccionados y al contexto del usuario.
    """
    codes = [c for c in selected_codes if c in DIALECTS] or ["AR", "BO", "PE", "PY"]
    country_names = ", ".join(DIALECTS[c].name for c in codes)

    # Seleccionar un subconjunto balanceado de términos clave para no saturar el límite de tokens
    per_country = max(6, 28 // len(codes))
    terms: list[str] = []
    for c in codes:
        for t in DIALECTS[c].whisper_prompt_terms[:per_country]:
            if t not in terms:
                terms.append(t)

    parts = [
        f"Conversación coloquial en español de {country_names}.",
        "Mantener voseo, modismos y jerga local: " + ", ".join(terms) + ".",
    ]
    if custom_terms.strip():
        parts.append(f"Nombres y palabras clave: {custom_terms.strip()}.")
    if custom_context.strip():
        parts.append(f"Contexto: {custom_context.strip()}.")

    # Mantener el prompt razonablemente breve (~550 chars) para respetar ventana de Whisper
    prompt = " ".join(parts)
    return prompt[:700]


def build_llm_glossary_block(selected_codes: list[str]) -> str:
    """Genera bloque de glosario y advertencias fonéticas para el post-procesador LLM."""
    codes = [c for c in selected_codes if c in DIALECTS] or ["AR", "BO", "PE", "PY"]
    sections: list[str] = []
    for c in codes:
        d = DIALECTS[c]
        glossary_lines = [f"  - {k}: {v}" for k, v in d.glossary.items()]
        pitfall_lines = [f"  * {p}" for p in d.phonetic_pitfalls]
        sections.append(
            f"### {d.name} ({d.short_desc})\n"
            f"Glosario de referencia:\n" + "\n".join(glossary_lines) + "\n"
            f"Errores frecuentes de Whisper a vigilar:\n" + "\n".join(pitfall_lines)
        )
    return "\n\n".join(sections)


def detect_glossary_matches(text: str, selected_codes: list[str]) -> list[dict[str, str]]:
    """Detecta términos de lunfardo/regionalismos presentes en el texto de forma 100% offline."""
    import re

    codes = [c for c in selected_codes if c in DIALECTS] or ["AR", "BO", "PE", "PY"]
    text_lower = text.lower()
    found: list[dict[str, str]] = []
    seen: set[str] = set()

    for c in codes:
        d = DIALECTS[c]
        for key, meaning in d.glossary.items():
            variants = [v.strip() for v in key.split("/")]
            for var in variants:
                # Ignorar anotaciones entre paréntesis en la búsqueda
                clean_var = re.sub(r"\([^)]*\)", "", var).strip().lower()
                if len(clean_var) < 2:
                    continue
                pattern = r"(?<!\w)" + re.escape(clean_var) + r"(?!\w)"
                if re.search(pattern, text_lower):
                    dedup_key = f"{c}:{key}"
                    if dedup_key not in seen:
                        seen.add(dedup_key)
                        found.append(
                            {
                                "term": key,
                                "region": d.name,
                                "code": c,
                                "meaning": meaning,
                            }
                        )
                    break

    return found
