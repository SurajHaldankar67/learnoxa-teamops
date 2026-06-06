from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db import models
from django.http import HttpResponseForbidden
from django.views.decorators.http import require_POST
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone

from tasks.forms import TaskCreateForm, TaskFilterForm, TaskForm, TaskStatusUpdateForm
from tasks.models import Task, TaskComment
from tasks.services import TaskService
from tasks.comment_service import CommentService


def user_is_ceo(user):
    """Utility helper to verify if the user is the CEO (Amit)."""
    return user.is_authenticated and user.username.lower() == "amit"


def can_view_task(user, task):
    """
    Evaluates whether a user can access a specific task.
    Access granted if user is the CEO, the explicit primary assignee,
    or part of the multi-user co-assignees collection.
    """
    if user_is_ceo(user):
        return True
    if task.assignee_id == user.id:
        return True
    # Evaluate inclusion in the co-assignees ManyToMany safe set
    return task.assigned_to.filter(id=user.id).exists()


def get_task_for_user_or_403(user, task_id):
    """
    Fetches a task using optimized relationship prefetching and validates
    multi-user authorization constraints.
    """
    task = get_object_or_404(
        Task.objects.select_related("assignee", "assigned_by", "blocked_by")
        .prefetch_related("assigned_to", "comments__author"),
        id=task_id,
    )
    if not can_view_task(user, task):
        return None
    return task


@login_required
def task_list(request):
    """
    Displays a filtered list of tasks. Non-CEO users can only view tasks
    where they are either the primary assignee or a co-assignee.
    """
    tasks = Task.objects.select_related(
        "assignee", "assigned_by", "blocked_by"
    ).prefetch_related("assigned_to").distinct()

    # Limit non-CEO visibility to tasks they are actively involved in
    if not user_is_ceo(request.user):
        tasks = tasks.filter(
            models.Q(assignee=request.user) | models.Q(assigned_to=request.user)
        ).distinct()

    form = TaskFilterForm(request.GET or None)
    status = priority = team = assignee = None
    overdue = False

    if form.is_valid():
        status = form.cleaned_data.get("status")
        priority = form.cleaned_data.get("priority")
        team = form.cleaned_data.get("team")
        assignee = form.cleaned_data.get("assignee")
        overdue = form.cleaned_data.get("overdue")

        if status:
            tasks = tasks.filter(status=status)
        if priority:
            tasks = tasks.filter(priority=priority)
        if team:
            tasks = tasks.filter(team=team)
        if assignee:
            # Filters tasks where the selected user is either a primary or co-assignee
            tasks = tasks.filter(
                models.Q(assignee=assignee) | models.Q(assigned_to=assignee)
            ).distinct()
        if overdue:
            tasks = tasks.filter(due_date__lt=timezone.localdate()).exclude(
                status="Completed"
            )

    paginator = Paginator(tasks, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "tasks/task_list.html",
        {
            "tasks": page_obj,
            "page_obj": page_obj,
            "filter_form": form,
            "status": status,
            "priority": priority,
            "team": team,
            "assignee": assignee,
            "overdue": overdue,
        }
    )


@login_required
def task_detail(request, task_id):
    """Renders details of a single task along with its comments and status forms."""
    task = get_task_for_user_or_403(request.user, task_id)
    if task is None:
        return HttpResponseForbidden("You do not have access to this task.")

    return render(
        request,
        "tasks/task_detail.html",
        {
            "task": task,
            "status_form": TaskStatusUpdateForm(instance=task),
            "audit_logs": task.audit_logs if hasattr(task, "audit_logs") else [],
            "comments": task.comments.all(),
        }
    )


@login_required
def task_create(request):
    """
    Handles multi-user task generation by aligning Form clean output
    with the atomic TaskService setup.
    """
    if request.method == "POST":
        form = TaskCreateForm(request.POST, current_user=request.user)
        if form.is_valid():
            task_type = form.cleaned_data["task_type"]
            assigned_to_users = form.cleaned_data.get("assigned_to")

            # Resolve the primary assignee strategy safely using defensive query evaluation
            if task_type == Task.PERSONAL and not user_is_ceo(request.user):
                primary_assignee = request.user
            else:
                if assigned_to_users and assigned_to_users.exists():
                    primary_assignee = assigned_to_users.first()
                else:
                    primary_assignee = request.user

            # Invoke service layer with multi-user configurations
            task = TaskService.create_task(
                title=form.cleaned_data["title"],
                description=form.cleaned_data["description"],
                assignee=primary_assignee,
                assigned_by=request.user,
                team=form.cleaned_data["team"],
                due_date=form.cleaned_data["due_date"],
                priority=form.cleaned_data["priority"],
                weight_percentage=form.cleaned_data["weight_percentage"],
                blocked_by=form.cleaned_data["blocked_by"],
                assigned_to_users=assigned_to_users,
                task_type=task_type,
                created_by=request.user
            )

            messages.success(request, "Task created successfully.")
            return redirect("task_detail", task_id=task.id)
    else:
        form = TaskCreateForm(current_user=request.user)

    return render(
        request,
        "tasks/task_form.html",
        {
            "form": form,
            "form_title": "Create Task",
            "submit_label": "Create Task",
        },
    )


@login_required
def task_update(request, task_id):
    """Allows the CEO to completely update task metadata fields and multi-user rosters."""
    if not user_is_ceo(request.user):
        return HttpResponseForbidden("Only the CEO can update task details.")

    task = get_object_or_404(Task, id=task_id)

    if request.method == "POST":
        form = TaskForm(request.POST, instance=task, current_user=request.user)
        if form.is_valid():
            update_payload = form.cleaned_data.copy()

            # Defensive synchronization using .first() to capture single primary field assignments
            assigned_to_users = update_payload.get("assigned_to")
            if assigned_to_users and assigned_to_users.exists():
                update_payload["assignee"] = assigned_to_users.first()

            TaskService.update_task(
                task=task,
                updated_by=request.user,
                **update_payload,
            )
            messages.success(request, "Task updated successfully.")
            return redirect("task_detail", task_id=task.id)
    else:
        form = TaskForm(instance=task, current_user=request.user)

    return render(
        request,
        "tasks/task_form.html",
        {
            "form": form,
            "task": task,
            "form_title": "Update Task",
            "submit_label": "Save Changes",
        },
    )


@login_required
def task_delete(request, task_id):
    """Allows CEO to delete target task instance."""
    if not user_is_ceo(request.user):
        return HttpResponseForbidden("Only the CEO can delete tasks.")

    task = get_object_or_404(Task, id=task_id)
    if request.method == "POST":
        TaskService.delete_task(task=task, deleted_by=request.user)
        messages.success(request, "Task deleted successfully.")
        return redirect("task_list")

    return render(request, "tasks/task_confirm_delete.html", {"task": task})


@login_required
@require_POST
def task_status_update(request, task_id):
    """Contextual state transition handler protecting status modifications against invalid workflows."""
    task = get_task_for_user_or_403(request.user, task_id)
    if task is None:
        return HttpResponseForbidden("You do not have access to this task.")

    form = TaskStatusUpdateForm(request.POST, instance=task)
    if form.is_valid():
        status = form.cleaned_data["status"]
        remarks = form.cleaned_data["remarks"]
        try:
            TaskService.update_status(
                task=task,
                status=status,
                updated_by=request.user,
                remarks=remarks
            )
            messages.success(request, "Task status updated.")
        except ValueError as error:
            messages.error(request, str(error))
    else:
        messages.error(request, "Invalid status update.")

    return redirect("task_detail", task_id=task.id)


@login_required
@require_POST
def task_complete(request, task_id):
    """Express macro handler to transition task states straight into Completed."""
    task = get_task_for_user_or_403(request.user, task_id)
    if task is None:
        return HttpResponseForbidden("You do not have access to this task.")

    try:
        TaskService.complete_task(task=task, completed_by=request.user)
        messages.success(request, "Task marked as completed.")
    except ValueError as error:
        messages.error(request, str(error))

    return redirect("task_detail", task_id=task.id)


@login_required
@require_POST
def add_comment(request, task_id):
    """Creates a comment and redirects safely back to task detail view."""
    task = get_task_for_user_or_403(request.user, task_id)
    if task is None:
        return HttpResponseForbidden("You do not have access to this task.")

    text = request.POST.get("text", "").strip()
    if not text:
        messages.error(request, "Comment text cannot be empty.")
        return redirect("task_detail", task_id=task.id)

    try:
        CommentService.add_comment(task=task, author=request.user, text=text)
        messages.success(request, "Comment added successfully.")
    except ValueError as error:
        messages.error(request, str(error))

    return redirect("task_detail", task_id=task.id)


@login_required
@require_POST
def delete_comment(request, comment_id):
    """Deletes a comment. Only authorized if user is the comment author or CEO."""
    comment = get_object_or_404(TaskComment.objects.select_related("task"), id=comment_id)
    task = comment.task

    if not can_view_task(request.user, task):
        return HttpResponseForbidden("You do not have access to this task.")

    if comment.author_id != request.user.id and not user_is_ceo(request.user):
        return HttpResponseForbidden("You are not authorized to delete this comment.")

    CommentService.delete_comment(comment=comment, deleted_by=request.user)
    messages.success(request, "Comment deleted successfully.")
    return redirect("task_detail", task_id=task.id)


from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from tasks.forms import TaskCompletionForm
from tasks.models import Task, TaskCompletion
from tasks.services import TaskService
from tasks.completion_service import CompletionService


def user_can_manage_completion(user, task):
   
    if user.username.lower() == "amit":
        return True

    if task.assignee_id == user.id:
        return True

    if task.assigned_by_id == user.id or task.created_by_id == user.id:
        return True

    if task.assigned_to.filter(id=user.id).exists():
        return True

    return False


# =====================================================================
# PHASE B: OPERATIONAL COMPLETION TRACKING ENDPOINTS (UNCOMMENTED & ACTIVE)
# =====================================================================

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_http_methods
from django.core.exceptions import ValidationError
from django.contrib import messages
from django.http import HttpResponseForbidden

from .models import Task, TaskCompletion
from .forms import TaskCompletionForm
from .completion_service import CompletionService

@login_required
@require_http_methods(["GET", "POST"])
def task_completion_create(request, task_id):
    """
    Renders the task completion entry flow.
    Applies Option B: Leverages an early view pre-check for quick UX feedback and immediate rejection,
    while relying on standard Django form validation syntax.
    """
    task = get_object_or_404(Task, id=task_id)

    # View-layer pre-check for clean UX (Option B)
    if not CompletionService.user_can_complete_task(task, request.user):
        return HttpResponseForbidden("Access Denied. You are not authorized to log completion criteria.")

    if request.method == "POST":
        form = TaskCompletionForm(request.POST)
        if form.is_valid():
            try:
                CompletionService.create_completion(
                    task=task,
                    completed_by=request.user,
                    start_time=form.cleaned_data["start_time"],
                    end_time=form.cleaned_data["end_time"],
                    completion_notes=form.cleaned_data.get("completion_notes", "")
                )
                messages.success(request, f"Task '{task.title}' marked completed successfully.")
                return redirect("task_detail", task_id=task.id)
            except ValidationError as err:
                form.add_error(None, err)
    else:
        form = TaskCompletionForm()

    context = {
        "form": form,
        "task": task,
        "is_create": True,
    }
    return render(request, "tasks/task_completion_form.html", context)


@login_required
def task_completion_detail(request, task_id):
    """
    Displays the explicit task telemetry tracking data metrics report sheet.
    """
    completion = get_object_or_404(
        TaskCompletion.objects.select_related("task", "completed_by"),
        task_id=task_id
    )

    if not user_can_manage_completion(request.user, completion.task):
        return HttpResponseForbidden("Access Denied. You do not have permissions to view this log.")

    context = {
        "completion": completion,
        "task": completion.task,
    }
    return render(request, "tasks/task_completion_detail.html", context)


@login_required
def task_completion_update(request, task_id):
    """
    Allows authorized supervisors or assignees to update duration logs or workflow descriptions.
    """
    completion = get_object_or_404(
        TaskCompletion.objects.select_related("task"),
        task_id=task_id
    )
    task = completion.task

    if not user_can_manage_completion(request.user, task):
        return HttpResponseForbidden("You are not authorized to update this completion log.")

    if request.method == "POST":
        form = TaskCompletionForm(request.POST, instance=completion)
        if form.is_valid():
            try:
                CompletionService.update_completion(
                    completion=completion,
                    updated_by=request.user,
                    start_time=form.cleaned_data["start_time"],
                    end_time=form.cleaned_data["end_time"],
                    completion_notes=form.cleaned_data.get("completion_notes", ""),
                )
                messages.success(request, "Completion tracking metrics updated successfully.")
                return redirect("task_detail", task_id=task.id)
            except ValidationError as err:
                form.add_error(None, err)
    else:
        form = TaskCompletionForm(instance=completion)

    context = {
        "form": form,
        "task": task,
        "completion": completion,
        "is_create": False,
    }
    return render(request, "tasks/task_completion_form.html", context)


@login_required
@require_http_methods(["GET", "POST"])
def task_completion_delete(request, task_id):
    """
    Safe two-way cycle for deletion operations.
    GET requests render a confirmation warning workspace, while POST processes the structural rollbacks.
    """
    completion = get_object_or_404(
        TaskCompletion.objects.select_related("task"),
        task_id=task_id
    )
    task = completion.task

    # Centralized governance check (safely handling superusers or 'amit')
    if not (request.user.is_superuser or request.user.username.lower() == "amit"):
        return HttpResponseForbidden("Access Denied. Only executive oversight handles structural log rollbacks.")

    if request.method == "POST":
        CompletionService.delete_completion(completion=completion, deleted_by=request.user)
        messages.success(request, f"Completion record for '{task.title}' has been successfully expunged.")
        return redirect("task_detail", task_id=task.id)

    context = {
        "completion": completion,
        "task": task,
    }
    return render(request, "tasks/task_completion_confirm_delete.html", context)