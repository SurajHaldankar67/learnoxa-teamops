from .models import SimpleNotification


def notification_context(request):

    if not request.user.is_authenticated:

        return {
            "unread_notifications": 0
        }

    count = SimpleNotification.objects.filter(
        user=request.user,
        is_read=False
    ).count()

    return {
        "unread_notifications": count
    }
