from django.contrib import admin
from reservas.models import JogoTabuleiro, Reserva


@admin.register(JogoTabuleiro)
class JogoTabuleiroAdmin(admin.ModelAdmin):
    list_display = ("codigo_exemplar", "nome", "categoria", "min_jogadores", "max_jogadores", "valor_hora", "ativo")
    list_filter = ("categoria", "ativo")
    search_fields = ("nome", "codigo_exemplar")


@admin.register(Reserva)
class ReservaAdmin(admin.ModelAdmin):
    list_display = ("jogo", "responsavel", "data", "hora_inicio", "hora_fim", "status")
    list_filter = ("status", "data", "jogo")
    search_fields = ("responsavel", "jogo__nome", "jogo__codigo_exemplar")
