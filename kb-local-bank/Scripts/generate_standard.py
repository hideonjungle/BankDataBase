from pathlib import Path
import requests

# Detectar carpeta raíz del proyecto automáticamente
BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output_standard"
PROMPT_FILE = BASE_DIR / "Prompts" / "system_prompt.txt"
SYSTEM_PROMPT = PROMPT_FILE.read_text(encoding="utf-8") if PROMPT_FILE.exists() else ""

MODEL = "qwen2.5-coder:14b"
OLLAMA_URL = "http://localhost:11434/api/generate"

OUTPUT_DIR.mkdir(exist_ok=True)
INPUT_DIR.mkdir(exist_ok=True)


OUTPUT_DIR.mkdir(exist_ok=True)

PROMPT = """
Actúa como un arquitecto de software especializado en sistemas bancarios legacy.

Analiza el siguiente código y genera documentación técnica en Markdown.

Debes incluir:

- proposito  y funcionalidad del programa (ESTO ES LO MAS IMPORTANTE DE TODO, SE EXTREMADAMENTE DETALLADO)
- estructuras internas relevantes
- tablas de base de datos (Solo mencionar la tabla y su función, no es necesario describir cada campo)
- programas llamados
- flujo de procesamiento
- manejo de errores

Devuelve solo Markdown y no pongas tildes 
SE DETALLADO EN CADA ASPECTO
ES IMPORTANTE NO USAR TILDES.
"""

def call_model(prompt):

    response = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.1,
                "num_predict": 2000
            }
        }
    )

    return response.json()["response"]


for file in INPUT_DIR.iterdir():

    code = file.read_text(errors="ignore")

    prompt = SYSTEM_PROMPT + "\n\n" + PROMPT + "\n\nCODIGO:\n" + code[:100000]

    result = call_model(prompt)

    output_file = OUTPUT_DIR / f"{file.stem}.md"

    output_file.write_text(result)

    print("Generado:", output_file)