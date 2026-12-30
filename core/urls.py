from django.contrib.auth import views as auth
from django.urls import path

from . import views as v
from .forms import LoginForm

urlpatterns = [
    path("", v.home, name="home"),
    path("health/", v.health),
    path("register/", v.register, name="register"),
    path("login/", auth.LoginView.as_view(template_name="form.html", authentication_form=LoginForm, extra_context={"title": "Sign in", "button": "Sign in"}), name="login"),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    path("approve/<int:pk>/", v.approve, name="approve"),
    path("intake/", v.intake, name="intake"),
    path("patient/<int:pk>/", v.patient, name="patient"),
    path("patient/<int:pk>/<str:kind>/", v.add, name="add"),
    path("order/<int:pk>/", v.order, name="order"),
    path("document/<int:pk>/", v.download, name="download"),
]
