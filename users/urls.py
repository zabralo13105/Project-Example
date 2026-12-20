from django.urls import path
from . import views

app_name = "users"

urlpatterns = [
    path("register/", views.register, name="register"),
    path("login/", views.login_view, name="login"),
    path("account/", views.account, name="account"),
    path("logout/", views.logout_view, name="logout"),
]
