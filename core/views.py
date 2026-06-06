from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.models import SimpleNotification
from core.services import log_action


@login_required
def notification_list(request):
    notifications = SimpleNotification.objects.filter(user=request.user).order_by(
        "-created_at"
    )
    return render(
        request,
        "core/notifications.html",
        {
            "notifications": notifications,
            "unread_count": notifications.filter(is_read=False).count(),
        },
    )


@login_required
@require_POST
def notification_mark_read(request, notification_id):
    notification = get_object_or_404(
        SimpleNotification,
        id=notification_id,
        user=request.user,
    )
    if not notification.is_read:
        notification.is_read = True
        notification.save(update_fields=["is_read"])
        log_action(
            action="Notification Read",
            user=request.user,
            target=str(notification.id),
            new_value=notification.message,
        )
    return redirect("notification_list")


@login_required
@require_POST
def notification_mark_all_read(request):
    updated = SimpleNotification.objects.filter(
        user=request.user,
        is_read=False,
    ).update(is_read=True)
    if updated:
        log_action(
            action="Notifications Read",
            user=request.user,
            target="SimpleNotification",
            new_value=f"{updated} notifications marked read",
        )
    return redirect("notification_list")
