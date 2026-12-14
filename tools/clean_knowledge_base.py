"""
SmartInterview - Knowledge Base cleanup utility.

Prepares the internal RAG knowledge base without destroying source material:

  * Relocates genuine educational reference documents to the subject root.
  * Converts Nodejs.pptx into a PDF (supported by the RAG pipeline) using PyMuPDF,
    so no fragile extra dependency is required.
  * Moves every irrelevant artifact (node_modules, project/solution dumps, code,
    package files, .env, README, bootstrap assets, GIFs, build output) into a
    project-level `kb_excluded/` folder instead of deleting them.

Nothing is ever permanently deleted - everything is preserved under kb_excluded/.
Run with:  python tools/clean_knowledge_base.py
"""
import shutil
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
KB_DIR = BASE_DIR / "knowledge_base"
EXCLUDED_DIR = BASE_DIR / "kb_excluded"

# Root-level educational documents that must be kept for WT.
WT_KEEP_ROOT = {
    "Unit 1.pdf",
    "UNIT III.pdf",
    "Unit1_MongoDB_Syllabus.pdf",
    "Unit2_NodeJs_Syllabus.pdf",
    "Cookies,Sessions and CORS_Exercises.docx",
    "NodeJS_Server_Side_Programming_Tasks.docx",
    "Nodejs.pptx",
}

# Genuine student guides that are buried inside project dumps -> relocate to root.
WT_RELOCATE = [
    ("Set1-Movie\\Movie Booking Backend - Student Guide.pdf", "Movie Booking Backend - Student Guide.pdf"),
    ("Set2-Restaurant\\Restaurant_Portal_Student_Guide.pdf", "Restaurant_Portal_Student_Guide.pdf"),
    ("Sample Project 3\\Sample Project 3\\Student Guide – Build Healthcare server.js.pdf",
     "Build Healthcare Server - Student Guide.pdf"),
]


def _move(src: Path, dest_dir: Path) -> None:
    if not src.exists():
        return
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / src.name
    if dest.exists():
        # Avoid overwrite collisions
        dest = dest_dir / f"{src.stem}__moved{src.suffix}"
    shutil.move(str(src), str(dest))
    print(f"  moved: {src.name}")


def convert_pptx_to_text() -> None:
    """Extract the Nodejs.pptx educational text into a .txt file the pipeline can read.

    Uses only the standard library (pptx files are ZIP archives of XML slides),
    so no fragile extra dependency is required.
    """
    import re
    import zipfile

    pptx = KB_DIR / "wt" / "Nodejs.pptx"
    target = KB_DIR / "wt" / "Nodejs_Slides.txt"
    if not pptx.exists() or target.exists():
        return
    try:
        texts: list[str] = []
        with zipfile.ZipFile(pptx) as archive:
            slide_names = sorted(
                (n for n in archive.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)),
                key=lambda n: int(re.search(r"slide(\d+)\.xml$", n).group(1)),
            )
            for idx, name in enumerate(slide_names, start=1):
                xml = archive.read(name).decode("utf-8", errors="ignore")
                runs = re.findall(r"<a:t>(.*?)</a:t>", xml, flags=re.DOTALL)
                # Unescape the handful of XML entities that appear in slide text.
                cleaned = [
                    r.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
                     .replace("&quot;", '"').replace("&apos;", "'").strip()
                    for r in runs
                ]
                cleaned = [c for c in cleaned if c]
                if cleaned:
                    texts.append(f"Slide {idx}\n" + "\n".join(cleaned))
        if texts:
            target.write_text("\n\n".join(texts), encoding="utf-8")
            print(f"  converted: Nodejs.pptx -> {target.name} ({len(texts)} slides)")
    except Exception as exc:  # pragma: no cover - defensive
        print(f"  WARNING: could not extract Nodejs.pptx text: {exc}")


def clean_wt() -> None:
    wt = KB_DIR / "wt"
    if not wt.exists():
        print("WT folder not found - skipping.")
        return
    print("Cleaning WT ...")

    # 1. Relocate genuine student guides out of the project dumps.
    for rel, new_name in WT_RELOCATE:
        src = wt / rel
        if src.exists():
            dest = wt / new_name
            if not dest.exists():
                shutil.move(str(src), str(dest))
                print(f"  relocated: {new_name}")

    # 2. Convert the PPTX so its educational text is usable by RAG.
    convert_pptx_to_text()

    # 3. Move every other top-level artifact to kb_excluded/wt/.
    excluded_wt = EXCLUDED_DIR / "wt"
    keep = WT_KEEP_ROOT | {n for _, n in WT_RELOCATE} | {"Nodejs_Slides.txt"}
    for entry in sorted(wt.iterdir()):
        if entry.name in keep:
            continue
        _move(entry, excluded_wt)


def clean_other_subjects() -> None:
    """Remove any stray code/build artifacts from other subjects (keep documents)."""
    allowed = {".pdf", ".docx", ".txt", ".pptx"}
    for code in ["cn", "daa", "se"]:
        folder = KB_DIR / code
        if not folder.exists():
            continue
        print(f"Scanning {code.upper()} ...")
        excluded = EXCLUDED_DIR / code
        for entry in sorted(folder.iterdir()):
            if entry.is_file() and entry.suffix.lower() not in allowed:
                _move(entry, excluded)
            elif entry.is_dir():
                # Keep only if it contains educational documents and is not a dump.
                name = entry.name.lower()
                if any(tag in name for tag in ["node_modules", "solution", "backend", "frontend", "dist", "build"]):
                    _move(entry, excluded)


def main() -> int:
    if not KB_DIR.exists():
        print(f"Knowledge base not found at {KB_DIR}")
        return 1
    clean_wt()
    clean_other_subjects()
    print(f"\nDone. Excluded material preserved under: {EXCLUDED_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())