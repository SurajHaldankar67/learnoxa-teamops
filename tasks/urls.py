from django.urls import path
from . import views

urlpatterns = [
    path("", views.task_list, name="task_list"),
    path("create/", views.task_create, name="task_create"),
    path("create-self/", views.MemberTaskCreateView.as_view(), name="member_task_create"),
    path("<int:task_id>/", views.task_detail, name="task_detail"),
    path("<int:task_id>/update/", views.task_update, name="task_update"),
    path("<int:task_id>/delete/", views.task_delete, name="task_delete"),
    path("<int:task_id>/status-update/", views.task_status_update, name="task_status_update"),
    path("<int:task_id>/complete/", views.task_complete, name="task_complete"),
    path("<int:task_id>/follow-up/", views.add_follow_up, name="add_follow_up"),

    # Contextual Comment Routing Structures
    path("<int:task_id>/comment/", views.add_comment, name="add_comment"),
    path("comment/<int:comment_id>/delete/", views.delete_comment, name="delete_comment"),


# Task Completion Router Paths
    path("task/<int:task_id>/completion/new/", views.task_completion_create, name="task_completion_create"),
    path("task/<int:task_id>/completion/", views.task_completion_detail, name="task_completion_detail"),
    path("task/<int:task_id>/completion/edit/", views.task_completion_update, name="task_completion_update"),
    path("task/<int:task_id>/completion/delete/", views.task_completion_delete, name="task_completion_delete"),
]
