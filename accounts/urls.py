from django.urls import path

from .views import home_redirect, account_settings


urlpatterns = [

    path(
        "",
        home_redirect,
        name="home"
    ),

    path(
        "account-settings/",
        account_settings,
        name="account_settings"
    ),

]
