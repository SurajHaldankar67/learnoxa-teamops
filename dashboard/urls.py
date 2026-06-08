from django.urls import path

from .views import ceo_dashboard
from .views import confirm_readiness
from .views import dashboard_home
from .views import member_dashboard
from .views import revoke_readiness
from .views import standups


urlpatterns = [

    path(
        "",
        dashboard_home,
        name="dashboard"
    ),




    path(
        "ceo/",
        ceo_dashboard,
        name="ceo_dashboard"
    ),

    path(
        "member/",
        member_dashboard,
        name="member_dashboard"
    ),

    path(
        "standups/",
        standups,
        name="standups"
    ),

    path(
        "readiness/confirm/",
        confirm_readiness,
        name="confirm_readiness"
    ),

    path(
        "readiness/revoke/",
        revoke_readiness,
        name="revoke_readiness"
    ),

]