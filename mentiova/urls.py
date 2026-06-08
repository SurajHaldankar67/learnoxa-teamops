from django.contrib import admin
from django.urls import path
from django.urls import include

urlpatterns = [

    path(
        "admin/",
        admin.site.urls
    ),

    path(
        "",
        include("accounts.urls")
    ),

    path(
        "dashboard/",
        include("dashboard.urls")
    ),

    path(
        "tasks/",
        include("tasks.urls")
    ),

    path(
        "notifications/",
        include("core.urls")
    ),

    path(
        "attendance/",
        include("attendance.urls")
    ),

    path(
        "",
        include("django.contrib.auth.urls")
    ),

]
