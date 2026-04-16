from pathlib import Path
import requests

# Detectar automáticamente la carpeta raíz del proyecto
BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output_deep"
PROMPT_FILE = BASE_DIR / "Prompts" / "system_prompt.txt"
SYSTEM_PROMPT = PROMPT_FILE.read_text(encoding="utf-8") if PROMPT_FILE.exists() else ""

MODEL = "deepseek-coder:33b"

OLLAMA_URL = "http://localhost:11434/api/generate"

OUTPUT_DIR.mkdir(exist_ok=True)
INPUT_DIR.mkdir(exist_ok=True)

PROMPT = """
Actúa como un arquitecto de software experto en ingeniería inversa de sistemas legacy.

Analiza el siguiente programa y genera documentación técnica muy detallada en Markdown.

La documentación debe incluir exactamente estas secciones:

# Información General
- nombre del programa
- tipo de tecnología (COBOL / Pro*C / PL/SQL / Script)
- tamaño aproximado
- propósito principal

# Funcionalidad Principal
Explica qué hace el programa dentro del sistema.

# Tablas de Base de Datos
Identifica tablas SQL reales usadas.

| Tabla | Propósito | Operación |

# APIs y Programas Relacionados
Detecta:
- CALL
- APIs externas
- programas invocados

# Flujo de Procesamiento
Reconstruye el flujo completo del programa.

# Funcionalidades Soportadas
Lista operaciones soportadas por el programa.

# Validaciones
Identifica validaciones importantes.

# Manejo de Errores
Detecta códigos de error o controles.

# Características Técnicas
Describe aspectos técnicos importantes.


# Historial de Cambios
Si hay comentarios históricos, reconstruye los cambios.

# Relaciones con Otros Programas

# Observaciones 

Incluye tablas, listas estructuradas y diagramas si es posible.

NO INVENTES COSAS, SOLO ANALIZA EL CODIGO REAL.

Devuelve solo Markdown limpio y no pongas tildes.
"""

def call_model(prompt):

    response = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.05,
                "num_predict": 3500,
                "num_ctx": 16384
            }
        },
        timeout=7200
    )

    response.raise_for_status()

    return response.json()["response"]


for file in INPUT_DIR.iterdir():

    if not file.is_file():
        continue

    print(f"\nAnalizando: {file.name}")

    code = file.read_text(errors="ignore")

    prompt = SYSTEM_PROMPT + "\n\n" + PROMPT + "\n\nCODIGO:\n" + code[:40000]

    result = call_model(prompt)

    output_file = OUTPUT_DIR / f"{file.stem}.md"

    output_file.write_text(result, encoding="utf-8")

    print("Documento generado:", output_file)