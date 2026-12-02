from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("reservas.urls")),
]

handler500 = "reservas.views.erro_500_handler"
