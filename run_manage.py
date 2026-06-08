import os
import sys

# Change to the project directory first to resolve paths correctly
os.chdir("C:/Users/Admin/PycharmProjects/Mentiova")
sys.path.insert(0, "C:/Users/Admin/PycharmProjects/Mentiova")

if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "mentiova.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)
