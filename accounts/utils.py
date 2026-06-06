from accounts.models import TeamMember


def is_ceo(user):

    if not user.is_authenticated:
        return False

    return user.username.lower() == "amit"


def is_member(user):

    return user.is_authenticated


def get_member_profile(user):

    try:
        return user.team_member
    except:
        return None
