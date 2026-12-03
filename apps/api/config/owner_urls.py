from django.contrib import admin
from django.urls import path

from .staff_access import owner_signup

urlpatterns = [
    path("admin/signup/", owner_signup, name="owner-signup"),
    path("admin/", admin.site.urls),
]
