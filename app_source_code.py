from docx import Document
from docx.shared import Pt
from pathlib import Path
from datetime import datetime

TASKS_ROOT = Path("tasks")
OUTPUT_FILE = "tasks_full_source_code.docx"

INCLUDE_EXTENSIONS = {
    ".py",
    ".html",
    ".css",
    ".js",
    ".txt",
    ".md",
}

SKIP_FOLDERS = {
    "__pycache__",
    ".git",
    ".venv",
    "venv",
    ".idea",
    ".pytest_cache",
}

total_files = 0
total_lines = 0

doc = Document()

doc.add_heading(
    "TASKS APPLICATION SOURCE CODE REPORT",
    level=0
)

doc.add_paragraph(
    f"Source Path: {TASKS_ROOT.resolve()}"
)

doc.add_paragraph(
    f"Generated On: {datetime.now()}"
)

doc.add_page_break()

# ==================================================
# STRUCTURE
# ==================================================

doc.add_heading(
    "TASKS APPLICATION STRUCTURE",
    level=1
)

for path in sorted(TASKS_ROOT.rglob("*")):

    if any(
        part in SKIP_FOLDERS
        for part in path.parts
    ):
        continue

    relative = path.relative_to(TASKS_ROOT)

    if path.is_dir():
        doc.add_paragraph(
            f"[DIR] {relative}"
        )

doc.add_page_break()

# ==================================================
# FILE EXPORT
# ==================================================

for file_path in sorted(TASKS_ROOT.rglob("*")):

    if not file_path.is_file():
        continue

    if any(
        part in SKIP_FOLDERS
        for part in file_path.parts
    ):
        continue

    if file_path.suffix not in INCLUDE_EXTENSIONS:
        continue

    relative = file_path.relative_to(TASKS_ROOT)

    print(f"Exporting: {relative}")

    total_files += 1

    doc.add_heading(
        str(relative),
        level=1
    )

    try:

        content = file_path.read_text(
            encoding="utf-8",
            errors="ignore"
        )

        lines = len(content.splitlines())
        total_lines += lines

        stat = file_path.stat()

        doc.add_paragraph(
            f"Size: {stat.st_size:,} bytes"
        )

        doc.add_paragraph(
            f"Lines: {lines:,}"
        )

        doc.add_paragraph(
            f"Modified: {datetime.fromtimestamp(stat.st_mtime)}"
        )

        p = doc.add_paragraph()

        run = p.add_run(content)

        run.font.name = "Courier New"
        run.font.size = Pt(8)

    except Exception as e:

        doc.add_paragraph(
            f"ERROR: {e}"
        )

    doc.add_page_break()

# ==================================================
# SUMMARY
# ==================================================

doc.add_heading(
    "SUMMARY",
    level=1
)

doc.add_paragraph(
    f"Files Exported: {total_files}"
)

doc.add_paragraph(
    f"Lines Exported: {total_lines}"
)

doc.save(OUTPUT_FILE)

print("=" * 80)
print("TASKS EXPORT COMPLETE")
print(f"Output File: {OUTPUT_FILE}")
print(f"Files: {total_files}")
print(f"Lines: {total_lines}")
print("=" * 80)