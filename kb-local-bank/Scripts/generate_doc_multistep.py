from pathlib import Path
import requests
import re
import json

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output_multistep"
LOG_DIR = BASE_DIR / "logs"
PROMPT_FILE = BASE_DIR / "Prompts" / "system_prompt.txt"
SYSTEM_PROMPT = PROMPT_FILE.read_text(encoding="utf-8") if PROMPT_FILE.exists() else ""

OLLAMA_URL = "http://localhost:11434/api/generate"

# Modelo principal
MODEL = "deepseek-coder:33b"

INPUT_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)
LOG_DIR.mkdir(exist_ok=True)


def call_model(prompt: str, tokens: int = 1200) -> str:
    response = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.05,
                "num_predict": tokens,
                "num_ctx": 16384
            }
        },
        timeout=7200
    )
    response.raise_for_status()
    return response.json()["response"]


# -------------------------
# ANALISIS ESTATICO BASICO
# -------------------------

def detect_calls(code: str):
    return sorted(list(set(re.findall(r'CALL\s+[\'"]?([A-Z0-9_]+)', code, re.IGNORECASE))))


def detect_performs(code: str):
    return sorted(list(set(re.findall(r'PERFORM\s+([A-Z0-9\-]+)', code, re.IGNORECASE))))


def detect_entry(code: str):
    return sorted(list(set(re.findall(r'ENTRY\s+[\'"]?([A-Z0-9_]+)', code, re.IGNORECASE))))


def detect_sql_tables(code: str):
    tables = []
    patterns = [
        r'FROM\s+([A-Z0-9_.$]+)',
        r'UPDATE\s+([A-Z0-9_.$]+)',
        r'INSERT\s+INTO\s+([A-Z0-9_.$]+)',
        r'DELETE\s+FROM\s+([A-Z0-9_.$]+)',
        r'JOIN\s+([A-Z0-9_.$]+)'
    ]

    for pattern in patterns:
        tables.extend(re.findall(pattern, code, re.IGNORECASE))

    # limpiar y deduplicar
    clean = []
    seen = set()
    for t in tables:
        t2 = t.strip().upper()
        if t2 and t2 not in seen and t2 != "DUAL":
            seen.add(t2)
            clean.append(t2)

    return clean


def detect_exec_sql_blocks(code: str):
    return re.findall(r'EXEC\s+SQL(.*?)END-EXEC', code, re.DOTALL | re.IGNORECASE)


def detect_file_type(file_name: str, code: str) -> str:
    ext = Path(file_name).suffix.lower()
    upper = code.upper()

    if ext == ".pco":
        return "Pro*C/COBOL"
    if ext in [".cbl", ".cob", ".src"]:
        if "IDENTIFICATION DIVISION" in upper or "PROCEDURE DIVISION" in upper:
            return "COBOL"
    if ext in [".sql", ".pkb", ".pks", ".pls"]:
        return "PL/SQL"
    if ext in [".sh", ".bat", ".cmd", ".ksh"]:
        return "Script"

    if "IDENTIFICATION DIVISION" in upper or "PROCEDURE DIVISION" in upper:
        return "COBOL"
    if "EXEC SQL" in upper:
        return "Pro*C/COBOL"
    if "CREATE OR REPLACE" in upper:
        return "PL/SQL"

    return "Legacy Source"


# -------------------------
# PIPELINE
# -------------------------

for file in INPUT_DIR.iterdir():
    if not file.is_file():
        continue

    print(f"\nAnalizando: {file.name}")

    code = file.read_text(encoding="utf-8", errors="ignore")
    file_type = detect_file_type(file.name, code)

    # limitar el código enviado si es gigantesco
    code_for_llm = code[:60000]

    static_calls = detect_calls(code)
    static_performs = detect_performs(code)
    static_entry = detect_entry(code)
    static_tables = detect_sql_tables(code)
    static_sql_blocks = detect_exec_sql_blocks(code)

    static_context = f"""
ANALISIS ESTATICO PREVIO

TIPO DETECTADO:
{file_type}

CALLS DETECTADOS:
{static_calls}

PERFORMS DETECTADOS:
{static_performs[:80]}

ENTRY POINTS DETECTADOS:
{static_entry}

TABLAS SQL DETECTADAS:
{static_tables}

BLOQUES EXEC SQL DETECTADOS:
{len(static_sql_blocks)}
"""

    # =====================
    # ETAPA 1
    # =====================
    print("Etapa 1/4 - Extracción estructural")

    prompt_1 = f"""
{SYSTEM_PROMPT}

Actúa como un analista técnico de sistemas bancarios legacy.

Tu única tarea es extraer estructura observable del programa.
No generes aún documentación final.

Debes identificar y devolver solo estas secciones:

TIPO DE COMPONENTE:
- ...

SECCIONES O BLOQUES IMPORTANTES:
- ...

PROGRAMAS O MODULOS INVOCADOS:
- ...

TABLAS SQL REALES OBSERVABLES:
- ...

INDICADORES FUNCIONALES OBSERVABLES:
- tipos de transacción
- causales
- estados
- flags
- códigos relevantes

COMENTARIOS HISTORICOS RELEVANTES:
- ...

Se detallado en cada apartado, usando solo evidencia del código.

ANALISIS ESTATICO:
{static_context}

CODIGO:
{code_for_llm}
"""

    stage_1 = call_model(prompt_1, tokens=1200)

    # =====================
    # ETAPA 2
    # =====================
    print("Etapa 2/4 - Análisis funcional")

    prompt_2 = f"""
{SYSTEM_PROMPT}

Actúa como un arquitecto de software experto en ingeniería inversa.

A partir del análisis estructural y del código, reconstruye únicamente la parte funcional del programa.

Devuelve solo estas secciones:

PROPOSITO Y FUNCIONALIDAD DEL PROGRAMA (ESTO ES LO MAS IMPORTANTE DE TODO, SE DETALLADO):
- ...

OPERACIONES O CASOS DE USO SOPORTADOS:
- ...

FLUJO FUNCIONAL PRINCIPAL:
1. ...
2. ...
3. ...

VALIDACIONES Y REGLAS DE NEGOCIO OBSERVABLES:
- ...

ERRORES O CONTROLES FUNCIONALES OBSERVABLES:
- ...

Se específico y técnico, usando solo evidencia del código.

ANALISIS ESTRUCTURAL:
{stage_1}

CODIGO:
{code_for_llm}
"""

    stage_2 = call_model(prompt_2, tokens=1600)

    # =====================
    # ETAPA 3
    # =====================
    print("Etapa 3/4 - Base de datos y dependencias")

    prompt_3 = f"""
{SYSTEM_PROMPT}

Actúa como un especialista en análisis técnico de programas bancarios legacy.

Tu tarea es analizar únicamente:
- tablas de base de datos
- operaciones SQL
- programas relacionados
- APIs o módulos externos

Devuelve solo estas secciones:

TABLAS PRINCIPALES:
| Tabla | Propósito | Operación |


PROGRAMAS Y MODULOS RELACIONADOS:
- ...

Se detallado y técnico, usando solo evidencia del código.

ANALISIS ESTATICO:
{static_context}

ANALISIS ESTRUCTURAL:
{stage_1}

CODIGO:
{code_for_llm}
"""

    stage_3 = call_model(prompt_3, tokens=1600)

    # =====================
    # ETAPA 4
    # =====================
    print("Etapa 4/4 - Consolidación final")

    prompt_4 = f"""
{SYSTEM_PROMPT}

Actúa como un arquitecto de software especializado en ingeniería inversa de sistemas legacy.

Debes generar documentación técnica del siguiente programa.

INFORMACIÓN CONFIRMADA (NO LA INVENTES, USA ESTA INFORMACIÓN):

Nombre del programa:
{file.stem}

Tipo detectado:
{file_type}

Programas llamados (CALL detectados):
{static_calls}

Tablas SQL detectadas:
{static_tables}

Número de bloques SQL:
{len(static_sql_blocks)}

Número de secciones PERFORM:
{len(static_performs)}

INSTRUCCIONES IMPORTANTES

1. Usa la información detectada arriba.
2. NO inventes tablas.
3. NO inventes APIs.
4. Si una tabla está en la lista, úsala.
5. Si un programa está en CALL, inclúyelo.
6. Si algo no es seguro, marca como "Inferencia".

Genera la documentación en este formato:

## 📋 Información General

- **Nombre del Programa**: {file.stem}
- **Tipo**: {file_type}
- **Propósito**: Describe la responsabilidad principal del programa.
- **Tamaño aproximado**: {len(code.splitlines())} líneas
- **Observaciones relevantes**: Programa legacy del sistema.

## 🎯 Funcionalidad Principal

Explica qué hace el programa basándote en el análisis funcional.

## 🗄️ Estructura de Base de Datos

### Tablas Principales

Usa SOLO estas tablas detectadas:

{static_tables}

Construye la tabla:

| Tabla | Propósito | Operación |

## 🔌 APIs y Llamados Externos

Programas detectados:

{static_calls}

Explica brevemente el rol probable de cada uno.

## 📊 Flujo de Procesamiento

Describe el flujo principal del programa en pasos.

## ⚙️ Funcionalidades Aplicables

Lista operaciones soportadas por el programa.

## ❌ Validaciones y Manejo de Errores

Incluye validaciones relevantes si son observables.

## 🔧 Características Técnicas

Aspectos técnicos importantes del programa.

## 🔗 Relaciones con Otros Programas

Describe cómo se relaciona con los programas llamados.

ANALISIS FUNCIONAL PREVIO:
{stage_2}

ANALISIS TECNICO PREVIO:
{stage_3}

Devuelve únicamente Markdown y no pongas tildes.


"""

    final_doc = call_model(prompt_4, tokens=2600)

    output_file = OUTPUT_DIR / f"{file.stem}.md"
    output_file.write_text(final_doc, encoding="utf-8")

    log_data = {
        "file": file.name,
        "file_type": file_type,
        "calls_detected": static_calls,
        "performs_detected_count": len(static_performs),
        "entry_detected": static_entry,
        "sql_tables_detected": static_tables,
        "sql_blocks_detected": len(static_sql_blocks),
        "output_file": output_file.name
    }

    log_file = LOG_DIR / f"{file.stem}_multistep.json"
    log_file.write_text(json.dumps(log_data, indent=2, ensure_ascii=False), encoding="utf-8")

    print("Documento generado:", output_file)
    print("Log generado:", log_file)