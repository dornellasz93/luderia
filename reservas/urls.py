from django.urls import path
from reservas import views

urlpatterns = [
    path("", views.dashboard_luderia, name="dashboard_luderia"),
    path("jogos/novo/", views.cadastrar_jogo, name="cadastrar_jogo"),
    path("reservas/nova/", views.criar_reserva, name="criar_reserva"),
    path("reservas/<int:reserva_id>/cancelar/", views.cancelar_reserva, name="cancelar_reserva"),
    path("reservas/<int:reserva_id>/concluir/", views.concluir_reserva, name="concluir_reserva"),
    path("simular-erro/", views.simular_erro, name="simular_erro"),
    path("simular-lentidao/", views.simular_lentidao, name="simular_lentidao"),
    path("health/", views.healthcheck, name="healthcheck"),
    path("metrics", views.metrics_view, name="prometheus_metrics"),
    path("metrics/", views.metrics_view, name="prometheus_metrics_slash"),
]
