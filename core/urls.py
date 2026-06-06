from django.urls import path

from core.views import notification_list
from core.views import notification_mark_all_read
from core.views import notification_mark_read


urlpatterns = [
    path(
        "",
        notification_list,
        name="notification_list",
    ),
    path(
        "<int:notification_id>/read/",
        notification_mark_read,
        name="notification_mark_read",
    ),
    path(
        "read-all/",
        notification_mark_all_read,
        name="notification_mark_all_read",
    ),
]
