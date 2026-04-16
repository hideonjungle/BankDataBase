from pathlib import Path
import requests
import re

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output_doc"
PROMPT_FILE = BASE_DIR / "Prompts" / "system_prompt.txt"
SYSTEM_PROMPT = PROMPT_FILE.read_text(encoding="utf-8") if PROMPT_FILE.exists() else ""

OLLAMA_URL = "http://localhost:11434/api/generate"

MODEL = "deepseek-coder:33b"

INPUT_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)


def call_model(prompt):

    response = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.05,
                "num_predict": 2000,
                "num_ctx": 16384
            }
        },
        timeout=7200
    )

    response.raise_for_status()

    return response.json()["response"]


# -------------------------
# ANALISIS ESTATICO
# -------------------------

def detect_calls(code):
    return list(set(re.findall(r'CALL\s+[\'"]?([A-Z0-9_]+)', code, re.IGNORECASE)))


def detect_tables(code):

    tables = []

    patterns = [
        r'FROM\s+([A-Z0-9_.$]+)',
        r'UPDATE\s+([A-Z0-9_.$]+)',
        r'INSERT\s+INTO\s+([A-Z0-9_.$]+)',
        r'DELETE\s+FROM\s+([A-Z0-9_.$]+)',
        r'JOIN\s+([A-Z0-9_.$]+)'
    ]

    for p in patterns:
        tables += re.findall(p, code, re.IGNORECASE)

    return list(set(tables))


def detect_performs(code):
    return list(set(re.findall(r'PERFORM\s+([A-Z0-9\-]+)', code, re.IGNORECASE)))


# -------------------------
# MAIN
# -------------------------

for file in INPUT_DIR.iterdir():

    if not file.is_file():
        continue

    print(f"\nAnalizando {file.name}")

    code = file.read_text(errors="ignore")

    calls = detect_calls(code)
    tables = detect_tables(code)
    performs = detect_performs(code)

    structural_context = f"""

STRUCTURAL ANALYSIS

CALL PROGRAMS:
{calls}

PERFORM SECTIONS:
{performs[:40]}

SQL TABLES DETECTED:
{tables}

"""

    prompt = f"""
{SYSTEM_PROMPT}

You are a senior legacy systems architect.

Analyze the following program and produce a technical documentation in Markdown.

Use the following structure.

## 📋 Información General

- Nombre del programa
- Tipo de tecnología
- Propósito del programa
- Tamaño aproximado
- Observaciones relevantes

## 🎯 Funcionalidad Principal

Explica detalladamente qué hace el programa.

## 🗄️ Estructura de Base de Datos

Tabla:

| Tabla | Propósito | Operación |

En operacion debe ir ( (INSERT, UPDATE, DELETE, MERGE, SELECT) dependioendo del contexto de uso de la tabla.)

## 🔌 APIs y Programas Relacionados

Lista programas detectados y explica su propósito.

## ⚙️ Flujo de Procesamiento

Describe el flujo principal del programa.

## ⚠️ Validaciones y Manejo de Errores

Explica brevemente validaciones y errores.

No pongas tildes


STRUCTURAL CONTEXT:

{structural_context}

CODE:

{code[:40000]}

Return clean Markdown.
"""

    result = call_model(prompt)

    output_file = OUTPUT_DIR / f"{file.stem}.md"

    output_file.write_text(result, encoding="utf-8")

    print("Documento generado:", output_file)