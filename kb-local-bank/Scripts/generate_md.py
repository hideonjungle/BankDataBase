from pathlib import Path
import requests
import json
import re
import hashlib
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output"
LOG_DIR = BASE_DIR / "logs"
CACHE_DIR = BASE_DIR / "cache"
PROMPT_FILE = BASE_DIR / "prompts" / "system_prompt.txt"

FAST_MODEL = "qwen2.5-coder:7b"
#DOC_MODEL = "qwen3-coder:480b-cloud"
DOC_MODEL = "qwen2.5-coder:14b"



OLLAMA_URL = "http://localhost:11434/api/generate"

OUTPUT_DIR.mkdir(exist_ok=True)
LOG_DIR.mkdir(exist_ok=True)
CACHE_DIR.mkdir(exist_ok=True)

system_prompt = PROMPT_FILE.read_text(encoding="utf-8")

# ============================
# CONFIG
# ============================

FAST_MAX_TOKENS = 220
DOC_MAX_TOKENS = 5000
CHUNK_SIZE = 20000
MAX_RELEVANT_SOURCE = 999999


# ============================
# UTILIDADES GENERALES
# ============================

def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()


def chunk_text(text: str, size: int):
    return [text[i:i+size] for i in range(0, len(text), size)]


def call_model(model: str, prompt: str, max_tokens: int):

    response = requests.post(
        OLLAMA_URL,
        json={
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {

                # Baja temperatura = análisis más preciso
                "temperature": 0.05,

                # Permite respuestas MUY largas
                "num_predict": max_tokens,

                # Contexto grande para analizar archivos largos
                "num_ctx": 16384,

                # Mejora coherencia en documentos largos
                "top_p": 0.9,

                # Reduce repeticiones
                "repeat_penalty": 1.05,

                # usa GPU si está disponible
                "num_gpu": 1

            }
        },
        timeout=7200
    )

    response.raise_for_status()

    return response.json()["response"]


def safe_read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def unique_keep_order(items):
    seen = set()
    out = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out


# ============================
# DETECCION DE TIPO
# ============================

def detect_file_type(file_path: Path, source_code: str) -> str:
    ext = file_path.suffix.lower()

    if ext in [".cbl", ".cob", ".cobol", ".pco", ".src"]:
        upper = source_code.upper()
        if "IDENTIFICATION DIVISION" in upper or "PROCEDURE DIVISION" in upper:
            return "cobol"
        if "EXEC SQL" in upper:
            return "proc"
        return "legacy_source"

    if ext in [".pc", ".pcc", ".c", ".h"]:
        if "EXEC SQL" in source_code.upper():
            return "proc"
        return "c_like"

    if ext in [".sql", ".pkb", ".pks", ".pls", ".plsql"]:
        return "plsql"

    if ext in [".sh", ".ksh", ".bat", ".cmd"]:
        return "script"

    upper = source_code.upper()
    if "IDENTIFICATION DIVISION" in upper or "PROCEDURE DIVISION" in upper:
        return "cobol"
    if "CREATE OR REPLACE" in upper or "DECLARE" in upper or "BEGIN" in upper:
        return "plsql"
    if "#!/BIN/" in upper or "ECHO " in upper or "SET " in upper:
        return "script"
    if "EXEC SQL" in upper:
        return "proc"

    return "generic"


# ============================
# ANALISIS ESTATICO COBOL / PROC
# ============================

def extract_cobol_working_storage(code: str):
    items = []
    in_ws = False

    for line in code.splitlines():
        u = line.upper()
        if "WORKING-STORAGE SECTION" in u:
            in_ws = True
            continue

        if in_ws and ("PROCEDURE DIVISION" in u or "LINKAGE SECTION" in u or "FILE SECTION" in u):
            break

        if in_ws:
            match = re.search(r'^\s*\d+\s+([A-Z0-9\-]+)', line, re.IGNORECASE)
            if match:
                items.append(match.group(1))

    return unique_keep_order(items)


def extract_cobol_linkage(code: str):
    items = []
    in_link = False

    for line in code.splitlines():
        u = line.upper()
        if "LINKAGE SECTION" in u:
            in_link = True
            continue

        if in_link and ("PROCEDURE DIVISION" in u or "WORKING-STORAGE SECTION" in u or "FILE SECTION" in u):
            break

        if in_link:
            match = re.search(r'^\s*\d+\s+([A-Z0-9\-]+)', line, re.IGNORECASE)
            if match:
                items.append(match.group(1))

    return unique_keep_order(items)


def extract_cobol_calls(code: str):
    calls = []
    for line in code.splitlines():
        match = re.search(r'CALL\s+[\'"]?([A-Z0-9\-_]+)', line, re.IGNORECASE)
        if match:
            calls.append(match.group(1).upper())
    return unique_keep_order(calls)


def extract_cobol_performs(code: str):
    performs = []
    for line in code.splitlines():
        match = re.search(r'PERFORM\s+([A-Z0-9\-]+)', line, re.IGNORECASE)
        if match:
            performs.append(match.group(1).upper())
    return unique_keep_order(performs)


def extract_cobol_entry_points(code: str):
    entries = []
    for line in code.splitlines():
        match = re.search(r'ENTRY\s+[\'"]?([A-Z0-9\-_]+)', line, re.IGNORECASE)
        if match:
            entries.append(match.group(1).upper())
    return unique_keep_order(entries)


def extract_exec_sql_blocks(code: str):
    return re.findall(r'EXEC\s+SQL(.*?)END-EXEC', code, re.DOTALL | re.IGNORECASE)


def extract_sql_tables_from_blocks(blocks):
    tables = []

    patterns = [
        r'\bFROM\s+([A-Z0-9_.$#]+)',
        r'\bUPDATE\s+([A-Z0-9_.$#]+)',
        r'\bINSERT\s+INTO\s+([A-Z0-9_.$#]+)',
        r'\bDELETE\s+FROM\s+([A-Z0-9_.$#]+)',
        r'\bMERGE\s+INTO\s+([A-Z0-9_.$#]+)',
        r'\bJOIN\s+([A-Z0-9_.$#]+)',
    ]

    for block in blocks:
        for pattern in patterns:
            for match in re.findall(pattern, block, re.IGNORECASE):
                cleaned = match.upper().strip()
                if cleaned not in ["DUAL"]:
                    tables.append(cleaned)

    return unique_keep_order(tables)


def extract_relevant_cobol_source(code: str) -> str:
    upper = code.upper()

    proc_match = re.search(r'PROCEDURE DIVISION(.*)', code, re.DOTALL | re.IGNORECASE)
    procedure = proc_match.group(0) if proc_match else ""

    exec_sql_blocks = extract_exec_sql_blocks(code)
    sql_text = "\n\n".join(exec_sql_blocks)

    # Tomamos el inicio del archivo porque suele tener comentarios, propósito e historial
    head = code[:6000]

    combined = f"""
===== INICIO DEL ARCHIVO =====
{head}

===== PROCEDURE DIVISION =====
{procedure[:12000]}

===== EXEC SQL =====
{sql_text[:4000]}
"""
    return combined[:MAX_RELEVANT_SOURCE]


# ============================
# ANALISIS ESTATICO PL/SQL
# ============================

def extract_plsql_objects(code: str):
    objs = []

    patterns = [
        r'CREATE\s+OR\s+REPLACE\s+PACKAGE\s+BODY\s+([A-Z0-9_.$#]+)',
        r'CREATE\s+OR\s+REPLACE\s+PACKAGE\s+([A-Z0-9_.$#]+)',
        r'CREATE\s+OR\s+REPLACE\s+PROCEDURE\s+([A-Z0-9_.$#]+)',
        r'CREATE\s+OR\s+REPLACE\s+FUNCTION\s+([A-Z0-9_.$#]+)',
    ]

    for pattern in patterns:
        objs.extend(re.findall(pattern, code, re.IGNORECASE))

    return unique_keep_order([o.upper() for o in objs])


def extract_plsql_called_objects(code: str):
    called = []

    patterns = [
        r'\b([A-Z0-9_.$#]+)\.([A-Z0-9_.$#]+)\s*\(',
        r'\bEXECUTE\s+IMMEDIATE\b',
    ]

    for pattern in patterns:
        matches = re.findall(pattern, code, re.IGNORECASE)
        for m in matches:
            if isinstance(m, tuple):
                called.append(f"{m[0].upper()}.{m[1].upper()}")
            else:
                called.append(str(m).upper())

    return unique_keep_order(called)


def extract_relevant_plsql_source(code: str) -> str:
    return code[:MAX_RELEVANT_SOURCE]


# ============================
# ANALISIS ESTATICO SCRIPTS
# ============================

def extract_script_commands(code: str):
    commands = []
    for line in code.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue

        match = re.match(r'([a-zA-Z0-9_\-./]+)', line)
        if match:
            commands.append(match.group(1))

    return unique_keep_order(commands[:60])


def extract_script_program_calls(code: str):
    calls = []

    patterns = [
        r'\bpython\s+([^\s]+)',
        r'\bperl\s+([^\s]+)',
        r'\bsh\s+([^\s]+)',
        r'\bksh\s+([^\s]+)',
        r'\b\./([^\s]+)',
        r'\b([A-Z0-9_\-./]+)\.sh\b',
        r'\b([A-Z0-9_\-./]+)\.bat\b',
        r'\b([A-Z0-9_\-./]+)\.cmd\b',
    ]

    for pattern in patterns:
        for m in re.findall(pattern, code, re.IGNORECASE):
            calls.append(m)

    return unique_keep_order(calls[:60])


def extract_relevant_script_source(code: str) -> str:
    return code[:MAX_RELEVANT_SOURCE]


# ============================
# ANALISIS GENERICO
# ============================

def build_static_analysis(file_type: str, source_code: str):
    data = {
        "file_type": file_type,
        "working_storage": [],
        "linkage": [],
        "calls": [],
        "performs": [],
        "entry_points": [],
        "sql_tables": [],
        "sql_blocks_count": 0,
        "plsql_objects": [],
        "script_commands": [],
        "relevant_source": source_code[:MAX_RELEVANT_SOURCE]
    }

    if file_type in ["cobol", "proc", "legacy_source"]:
        sql_blocks = extract_exec_sql_blocks(source_code)
        data["working_storage"] = extract_cobol_working_storage(source_code)
        data["linkage"] = extract_cobol_linkage(source_code)
        data["calls"] = extract_cobol_calls(source_code)
        data["performs"] = extract_cobol_performs(source_code)
        data["entry_points"] = extract_cobol_entry_points(source_code)
        data["sql_tables"] = extract_sql_tables_from_blocks(sql_blocks)
        data["sql_blocks_count"] = len(sql_blocks)
        data["relevant_source"] = extract_relevant_cobol_source(source_code)

    elif file_type == "plsql":
        sql_blocks = extract_exec_sql_blocks(source_code)
        data["plsql_objects"] = extract_plsql_objects(source_code)
        data["calls"] = extract_plsql_called_objects(source_code)
        data["sql_tables"] = extract_sql_tables_from_blocks([source_code]) + extract_sql_tables_from_blocks(sql_blocks)
        data["sql_tables"] = unique_keep_order(data["sql_tables"])
        data["sql_blocks_count"] = len(sql_blocks)
        data["relevant_source"] = extract_relevant_plsql_source(source_code)

    elif file_type == "script":
        data["script_commands"] = extract_script_commands(source_code)
        data["calls"] = extract_script_program_calls(source_code)
        data["relevant_source"] = extract_relevant_script_source(source_code)

    return data


# ============================
# PROMPTS
# ============================

def build_fast_prompt(file_name: str, file_type: str, chunk: str, static_data: dict) -> str:
    return f"""
Analiza este fragmento de archivo fuente de tipo {file_type}.

Tu objetivo es extraer hechos técnicos observables, no redactar la documentación final.

REGLAS:
- No inventes.
- Si algo no es claro, dilo.
- En COBOL, WORKING-STORAGE y estructuras internas NO son tablas SQL.
- Solo considera tablas de base de datos si aparecen en SQL.
- Sé concreto y técnico.

CONTEXTO ESTRUCTURAL DETECTADO:
- Tipo detectado: {file_type}
- CALL / dependencias: {static_data.get('calls', [])[:20]}
- Tablas SQL detectadas: {static_data.get('sql_tables', [])[:20]}
- ENTRY POINTS: {static_data.get('entry_points', [])[:20]}
- PERFORMS: {static_data.get('performs', [])[:20]}

Devuelve SOLO estas secciones:

HECHOS:
- ...

Proposito y Funcionalidad del programa (Este es el foco principal, debe ser lo mas detallada posible):
- ...

VALIDACIONES OBSERVABLES:
- ...

DEPENDENCIAS OBSERVABLES:
- ...

SQL OBSERVABLE:
- ...

CODIGO:
{chunk}
"""


def build_final_prompt(file_name: str, file_type: str, static_data: dict, combined_draft: str, relevant_source: str) -> str:
    return f"""
{system_prompt}

ARCHIVO ANALIZADO: {file_name}
TIPO DETECTADO: {file_type}

ANALISIS ESTATICO AUTOMATICO:
- Variables WORKING-STORAGE: {static_data.get('working_storage', [])[:40]}
- Parámetros LINKAGE: {static_data.get('linkage', [])[:30]}
- CALL / dependencias: {static_data.get('calls', [])[:30]}
- ENTRY POINTS: {static_data.get('entry_points', [])[:20]}
- PERFORMS / procesos: {static_data.get('performs', [])[:40]}
- Objetos PL/SQL: {static_data.get('plsql_objects', [])[:30]}
- Tablas SQL reales detectadas: {static_data.get('sql_tables', [])[:40]}
- Comandos de script: {static_data.get('script_commands', [])[:30]}
- Bloques SQL detectados: {static_data.get('sql_blocks_count', 0)}

BORRADOR TECNICO PREVIO:
{combined_draft}

FRAGMENTOS RELEVANTES DEL CODIGO:
{relevant_source}

INSTRUCCIONES ADICIONALES:
- Si no hay tablas SQL reales, dilo explícitamente.
- Si una estructura es interna, descríbela como estructura interna, buffer, variable de trabajo, cursor o parámetro, según corresponda.
- Quiero una documentación más detallada de lo normal.
- En Flujo de Procesamiento, desarrolla el recorrido lógico con suficiente detalle.
- No confundas estructuras internas con tablas de base de datos.

Genera la documentación completa siguiendo exactamente la estructura solicitada.
"""


# ============================
# CACHE
# ============================

def load_cached_result(file_hash: str):
    cache_path = CACHE_DIR / f"{file_hash}.json"
    if cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8"))
    return None


def save_cached_result(file_hash: str, payload: dict):
    cache_path = CACHE_DIR / f"{file_hash}.json"
    cache_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


# ============================
# MAIN
# ============================

for file_path in INPUT_DIR.iterdir():
    if not file_path.is_file():
        continue

    print("\n====================================")
    print(f"Procesando archivo: {file_path.name}")
    print("====================================")

    source_code = safe_read(file_path)
    file_hash = sha256_text(source_code)
    start_time = datetime.now()

    cached = load_cached_result(file_hash)
    if cached:
        print("Usando resultado desde cache...")
        output_file = OUTPUT_DIR / f"{file_path.stem}.md"
        output_file.write_text(cached["markdown"], encoding="utf-8")

        log_data = {
            "file": file_path.name,
            "file_hash": file_hash,
            "cache_used": True,
            "output_file": output_file.name,
            "status": "success"
        }

        log_file = LOG_DIR / f"{file_path.stem}.json"
        log_file.write_text(json.dumps(log_data, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Documento generado desde cache: {output_file}")
        continue

    file_type = detect_file_type(file_path, source_code)
    static_data = build_static_analysis(file_type, source_code)
    relevant_source = static_data["relevant_source"]
    chunks = chunk_text(relevant_source, CHUNK_SIZE)

    print(f"Tipo detectado: {file_type}")
    print(f"Chunks relevantes: {len(chunks)}")
    print("Ejecutando análisis rápido por chunks...")

    drafts = []

    for i, chunk in enumerate(chunks):
        print(f"Chunk {i+1}/{len(chunks)}")
        fast_prompt = build_fast_prompt(file_path.name, file_type, chunk, static_data)
        draft = call_model(FAST_MODEL, fast_prompt, FAST_MAX_TOKENS)
        drafts.append(draft)

    combined_draft = "\n\n".join(drafts)

    print("Generando documentación final detallada...")
    final_prompt = build_final_prompt(file_path.name, file_type, static_data, combined_draft, relevant_source)
    markdown = call_model(DOC_MODEL, final_prompt, DOC_MAX_TOKENS)

    output_file = OUTPUT_DIR / f"{file_path.stem}.md"
    output_file.write_text(markdown, encoding="utf-8")

    end_time = datetime.now()

    cache_payload = {
        "file": file_path.name,
        "file_hash": file_hash,
        "markdown": markdown
    }
    save_cached_result(file_hash, cache_payload)

    log_data = {
        "file": file_path.name,
        "file_hash": file_hash,
        "file_type": file_type,
        "draft_model": FAST_MODEL,
        "doc_model": DOC_MODEL,
        "chunks": len(chunks),
        "working_storage_vars": len(static_data.get("working_storage", [])),
        "linkage_vars": len(static_data.get("linkage", [])),
        "calls": static_data.get("calls", []),
        "entry_points": static_data.get("entry_points", []),
        "performs": static_data.get("performs", []),
        "plsql_objects": static_data.get("plsql_objects", []),
        "sql_tables": static_data.get("sql_tables", []),
        "script_commands": static_data.get("script_commands", []),
        "sql_blocks_count": static_data.get("sql_blocks_count", 0),
        "cache_used": False,
        "start_time": start_time.isoformat(),
        "end_time": end_time.isoformat(),
        "output_file": output_file.name,
        "status": "success"
    }

    log_file = LOG_DIR / f"{file_path.stem}.json"
    log_file.write_text(json.dumps(log_data, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Documento generado: {output_file}")
    print(f"Log guardado en: {log_file}")