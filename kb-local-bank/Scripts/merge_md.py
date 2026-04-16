from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_DIR = BASE_DIR / "output"
OUTPUT_FILE = BASE_DIR / "knowledge_base.md"

md_files = sorted(INPUT_DIR.glob("*.md"))

def generate_anchor(title: str):
    """
    Convierte un titulo en anchor markdown compatible
    """
    return title.lower().replace(" ", "-").replace(".", "").replace("_", "-")

with OUTPUT_FILE.open("w", encoding="utf-8") as out:

    # -------------------------
    # TITULO PRINCIPAL
    # -------------------------
    out.write("# Base de Conocimiento\n\n")
    out.write("## Indice de Programas\n\n")

    # -------------------------
    # INDICE
    # -------------------------
    for md in md_files:
        title = md.stem
        anchor = generate_anchor(title)
        out.write(f"- [{title}](#{anchor})\n")

    out.write("\n---\n\n")

    # -------------------------
    # CONTENIDO
    # -------------------------
    for md in md_files:
        title = md.stem
        anchor = generate_anchor(title)

        out.write(f"\n# {title}\n")
        out.write(f"<a name=\"{anchor}\"></a>\n\n")

        content = md.read_text(encoding="utf-8", errors="ignore")

        out.write(content)
        out.write("\n\n---\n\n")

print(f"Archivo generado: {OUTPUT_FILE}")