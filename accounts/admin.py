from django.contrib import admin

from .models import Department
from .models import Designation
from .models import TeamMember


admin.site.register(Department)
admin.site.register(Designation)
admin.site.register(TeamMember)
