# pyrefly: ignore [missing-import]
from docx import Document
from docx.shared import Pt
from pathlib import Path
from datetime import datetime

# ==================================================
# CONFIG
# ==================================================

PROJECT_ROOT = Path(".")
OUTPUT_FILE = "mentiova_full_source_code.docx"

INCLUDE_EXTENSIONS = {
    ".py",
    ".html",
    ".css",
    ".js",
    ".txt",
    ".md",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".ini",
    ".env",
    ".bat",
    ".sh",
}

SKIP_FOLDERS = {
    "__pycache__",
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "dist",
    "build",
    "media",
    "staticfiles",
    "migrations",
    ".idea",
    ".pytest_cache",
}

# ==================================================
# HELPERS
# ==================================================

total_files = 0
total_lines = 0

doc = Document()

title = doc.add_heading(
    "MENTIOVA SOURCE CODE REPORT",
    level=0
)

doc.add_paragraph(
    f"Project Path: {PROJECT_ROOT.resolve()}"
)

doc.add_paragraph(
    f"Generated On: {datetime.now()}"
)

doc.add_page_break()

# ==================================================
# DIRECTORY STRUCTURE
# ==================================================

doc.add_heading(
    "PROJECT STRUCTURE",
    level=1
)

for path in sorted(PROJECT_ROOT.rglob("*")):

    if any(
        part in SKIP_FOLDERS
        for part in path.parts
    ):
        continue

    relative = path.relative_to(PROJECT_ROOT)

    if path.is_dir():
        doc.add_paragraph(
            f"[DIR] {relative}"
        )

doc.add_page_break()

# ==================================================
# SOURCE CODE EXPORT
# ==================================================

all_files = sorted(PROJECT_ROOT.rglob("*"))

for file_path in all_files:

    if not file_path.is_file():
        continue

    if any(
        part in SKIP_FOLDERS
        for part in file_path.parts
    ):
        continue

    if (
        file_path.suffix not in INCLUDE_EXTENSIONS
        and file_path.name not in INCLUDE_EXTENSIONS
    ):
        continue

    relative_path = file_path.relative_to(PROJECT_ROOT)

    print(f"Adding: {relative_path}")

    total_files += 1

    doc.add_heading(
        str(relative_path),
        level=1
    )

    try:

        content = file_path.read_text(
            encoding="utf-8",
            errors="ignore"
        )

        line_count = len(content.splitlines())
        total_lines += line_count

        stat = file_path.stat()

        doc.add_paragraph(
            f"Size: {stat.st_size:,} bytes"
        )

        doc.add_paragraph(
            f"Lines: {line_count:,}"
        )

        doc.add_paragraph(
            f"Modified: "
            f"{datetime.fromtimestamp(stat.st_mtime)}"
        )

        p = doc.add_paragraph()

        run = p.add_run(content)

        run.font.name = "Courier New"
        run.font.size = Pt(8)

    except Exception as e:

        doc.add_paragraph(
            f"ERROR READING FILE: {e}"
        )

    doc.add_page_break()

# ==================================================
# SUMMARY
# ==================================================

summary = doc.add_heading(
    "PROJECT SUMMARY",
    level=1
)

doc.add_paragraph(
    f"Total Files Exported: {total_files:,}"
)

doc.add_paragraph(
    f"Total Lines of Code: {total_lines:,}"
)

# ==================================================
# SAVE
# ==================================================

doc.save(OUTPUT_FILE)

print()
print("=" * 80)
print("EXPORT COMPLETE")
print(f"Output File: {OUTPUT_FILE}")
print(f"Files Exported: {total_files:,}")
print(f"Lines Exported: {total_lines:,}")
print("=" * 80)