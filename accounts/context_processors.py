from .utils import is_ceo


def user_context(request):

    return {
        "is_ceo": is_ceo(request.user)
    }
