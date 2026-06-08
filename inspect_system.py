import os
import sys
import sqlite3
from pathlib import Path

# Setup Django Environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'mentiova.settings')
import django
django.setup()

from tasks.models import Task

def check_validation_messages():
    print("=== 1. SEARCHING CODEBASE FOR VALIDATION MESSAGES ===")
    root = Path(".")
    matches = []
    search_queries = ["Total project weights cannot exceed 100%", "Other tasks sum to"]
    
    for path in root.rglob("*.py"):
        if ".venv" in path.parts or "migrations" in path.parts:
            continue
        try:
            content = path.read_text(encoding="utf-8")
            for q in search_queries:
                if q in content:
                    matches.append((path, q))
        except Exception:
            pass
            
    for path in root.rglob("*.html"):
        try:
            content = path.read_text(encoding="utf-8")
            for q in search_queries:
                if q in content:
                    matches.append((path, q))
        except Exception:
            pass
            
    if not matches:
        print("Result: 0 matches found in python/html files.")
    else:
        for path, q in matches:
            print(f"Match found in {path} for query '{q}'")
    print()

def check_task_model():
    print("=== 2. INSPECTING TASK MODEL FIELDS ===")
    fields = [f.name for f in Task._meta.get_fields()]
    has_field = "weight_percentage" in fields
    print(f"Task fields: {fields}")
    print(f"Contains 'weight_percentage' in Django Model? {has_field}")
    print()

def check_template():
    print("=== 3. INSPECTING TEMPLATE (task_form.html) ===")
    template_path = Path("templates/tasks/task_form.html")
    if template_path.exists():
        content = template_path.read_text(encoding="utf-8")
        has_render = "weight_percentage" in content
        print(f"Contains 'weight_percentage' in task_form.html? {has_render}")
    else:
        print("task_form.html not found.")
    print()

def check_db_schema():
    print("=== 4. INSPECTING SQLITE DATABASE SCHEMA ===")
    db_path = Path("db.sqlite3")
    if db_path.exists():
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(tasks_task);")
        columns = [row[1] for row in cursor.fetchall()]
        has_column = "weight_percentage" in columns
        print(f"Database columns in 'tasks_task' table: {columns}")
        print(f"Contains 'weight_percentage' column in SQLite DB? {has_column}")
        conn.close()
    else:
        print("db.sqlite3 not found.")
    print()

if __name__ == "__main__":
    check_validation_messages()
    check_task_model()
    check_template()
    check_db_schema()
