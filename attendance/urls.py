from django.urls import path

from attendance import views


urlpatterns = [
    path("", views.attendance_home, name="attendance_home"),
    path("leave/new/", views.leave_create, name="leave_create"),
    path("late/new/", views.late_create, name="late_create"),
    path("leave/<int:request_id>/<str:decision>/", views.leave_decision, name="leave_decision"),
    path("late/<int:request_id>/<str:decision>/", views.late_decision, name="late_decision"),
]
