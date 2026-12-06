"""Package the current RAG artifacts, FastAPI source, and built UI for Colab."""
from __future__ import annotations

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
BASE_BUNDLE = ROOT / "adaptive_rag_colab_bundle.zip"
OUTPUT_BUNDLE = ROOT / "adaptive_rag_demo_colab_bundle.zip"
REPLACED_PREFIXES = ("adaptive_rag/",)
REPLACED_FILES = {"README.md", "requirements.txt"}


def main() -> None:
    if not BASE_BUNDLE.exists():
        raise FileNotFoundError(BASE_BUNDLE)
    ui = ROOT / "demo-ui" / "dist" / "client"
    if not (ui / "index.html").exists():
        raise FileNotFoundError("Build demo-ui before packaging the Colab demo.")

    with ZipFile(BASE_BUNDLE) as source, ZipFile(OUTPUT_BUNDLE, "w", ZIP_DEFLATED) as target:
        for item in source.infolist():
            if item.filename in REPLACED_FILES or item.filename.startswith(REPLACED_PREFIXES):
                continue
            target.writestr(item, source.read(item.filename))

        for relative in (Path("README.md"), Path("requirements.txt")):
            target.write(ROOT / relative, relative.as_posix())

        for source_dir in (ROOT / "adaptive_rag", ui):
            for path in source_dir.rglob("*"):
                if not path.is_file() or "__pycache__" in path.parts:
                    continue
                target.write(path, path.relative_to(ROOT).as_posix())

    print(f"Created {OUTPUT_BUNDLE} ({OUTPUT_BUNDLE.stat().st_size / (1024 ** 2):.1f} MB)")


if __name__ == "__main__":
    main()
