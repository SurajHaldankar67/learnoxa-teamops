from accounts.models import TeamMember
from django.contrib.auth.models import User


def is_ceo(user):
    # Primary rule
    if not user or not user.is_authenticated:
        return False

    try:
        if hasattr(user, "team_member") and user.team_member.designation:
            if user.team_member.designation.name == "CEO":
                return True
    except:
        pass

    # Temporary fallback only for legacy records/tests
    # TODO: Remove username fallback after CEO role migration is completed.
    if user.username.lower() == "amit":
        return True

    return False


def is_member(user):

    return user.is_authenticated


def get_member_profile(user):

    try:
        return user.team_member
    except:
        return None


def get_ceo_user():
    """Dynamically resolves and returns the CEO User instance."""
    try:
        # Find user with CEO designation first
        ceo = User.objects.filter(team_member__designation__name="CEO", is_active=True).first()
        if ceo:
            return ceo
    except:
        pass
    
    # Fallback to the username "amit"
    # TODO: Remove username fallback after CEO role migration is completed.
    try:
        return User.objects.filter(username__iexact="amit", is_active=True).first()
    except:
        return None

