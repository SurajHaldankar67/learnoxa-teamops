import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "mentiova.settings")
django.setup()

from django.contrib.auth.models import User

users = User.objects.all()
with open("C:/Users/Admin/PycharmProjects/Mentiova/temp.txt", "w") as f:
    for u in users:
        f.write(f"Username: {u.username}, is_superuser: {u.is_superuser}\n")
