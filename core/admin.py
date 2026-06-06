from django.contrib import admin

from .models import AuditLog
from .models import SimpleNotification


admin.site.register(AuditLog)
admin.site.register(SimpleNotification)
