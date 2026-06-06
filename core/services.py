from .models import AuditLog
from .models import SimpleNotification


def log_action(
    action,
    user=None,
    target=None,
    old_value=None,
    new_value=None
):

    return AuditLog.objects.create(
        action=action,
        user=user,
        target=target,
        old_value=old_value,
        new_value=new_value
    )


def notify_user(
    user,
    message
):

    return SimpleNotification.objects.create(
        user=user,
        message=message
    )
