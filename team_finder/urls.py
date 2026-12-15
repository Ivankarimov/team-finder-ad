from django.contrib import admin
from django.urls import include, path


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("projects.urls")),
    path("api/users/", include("users.urls")),
    path("users/", include("users.web_urls")),
]
