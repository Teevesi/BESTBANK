from typing import Any, cast

from django.urls import path

from . import views

urlpatterns = [
    path("", views.index, name = "index"),
    path("login/", views.login_view, name = "login"),
    path("logout/", views.logout_view, name= "logout"),
    path("register/", views.register_view, name = "register"),
    path("dashboard/", views.dashboard_view, name = "dashboard"),
    path("transaction/", views.transaction_view, name = "transaction"),
    path("account/<int:account_id>/", views.account_details, name="account_details"),
    path("transaction-search/", views.transaction_search, name = "transaction_search"),
]