from django.core.exceptions import ValidationError
from django.db import models


class CategoriaJogo(models.TextChoices):
    ESTRATEGIA = "ESTRATEGIA", "Estratégia / Eurogame"
    COOPERATIVO = "COOPERATIVO", "Cooperativo"
    PARTY = "PARTY", "Party Game / Galera"
    FAMILIAR = "FAMILIAR", "Familiar"
    CARD_GAME = "CARD_GAME", "Card Game / Deckbuilding"
    TEMATICO = "TEMATICO", "Temático / Ameritrash"


class StatusReserva(models.TextChoices):
    ATIVA = "ATIVA", "Ativa (Reservado / Em Uso)"
    CONCLUIDA = "CONCLUIDA", "Concluída (Jogo Devolvido)"
    CANCELADA = "CANCELADA", "Cancelada"


class JogoTabuleiro(models.Model):
    """Recurso disponível para reserva/aluguel na Luderia."""

    nome = models.CharField("Nome do Jogo", max_length=120)
    codigo_exemplar = models.CharField(
        "Código do Exemplar",
        max_length=30,
        unique=True,
        help_text="Ex: LUD-01, CATAN-01",
    )
    categoria = models.CharField(
        "Categoria",
        max_length=20,
        choices=CategoriaJogo.choices,
        default=CategoriaJogo.FAMILIAR,
    )
    min_jogadores = models.PositiveSmallIntegerField("Mín. Jogadores", default=2)
    max_jogadores = models.PositiveSmallIntegerField("Máx. Jogadores", default=4)
    valor_hora = models.DecimalField(
        "Taxa de Aluguel/Hora (R$)",
        max_digits=6,
        decimal_places=2,
        default=15.00,
    )
    ativo = models.BooleanField("Disponível no Acervo", default=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Jogo de Tabuleiro"
        verbose_name_plural = "Jogos de Tabuleiro"
        ordering = ["nome", "codigo_exemplar"]

    def __str__(self):
        return f"{self.nome} ({self.codigo_exemplar})"


class Reserva(models.Model):
    """Reserva de aluguel de um exemplar de jogo de tabuleiro em data e horário definidos."""

    jogo = models.ForeignKey(
        JogoTabuleiro,
        on_delete=models.PROTECT,
        related_name="reservas",
        verbose_name="Jogo de Tabuleiro (Recurso)",
    )
    responsavel = models.CharField("Responsável pela Reserva", max_length=120)
    mesa_ou_contato = models.CharField(
        "Mesa / Contato",
        max_length=80,
        blank=True,
        help_text="Ex: Mesa 03 ou (11) 98888-7777",
    )
    data = models.DateField("Data da Reserva")
    hora_inicio = models.TimeField("Horário de Início")
    hora_fim = models.TimeField("Horário de Término")
    status = models.CharField(
        "Status",
        max_length=15,
        choices=StatusReserva.choices,
        default=StatusReserva.ATIVA,
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Reserva de Jogo"
        verbose_name_plural = "Reservas de Jogos"
        ordering = ["-data", "hora_inicio"]

    def __str__(self):
        return (
            f"{self.jogo.nome} [{self.jogo.codigo_exemplar}] - {self.responsavel} "
            f"({self.data:%d/%m/%Y} {self.hora_inicio:%H:%M}-{self.hora_fim:%H:%M})"
        )

    def buscar_conflitos(self):
        """Retorna queryset de reservas ATIVAS que conflitam no mesmo jogo, data e intervalo."""
        if not self.jogo_id or not self.data or not self.hora_inicio or not self.hora_fim:
            return Reserva.objects.none()

        qs = Reserva.objects.filter(
            jogo_id=self.jogo_id,
            data=self.data,
            status=StatusReserva.ATIVA,
            hora_inicio__lt=self.hora_fim,
            hora_fim__gt=self.hora_inicio,
        )
        if self.pk:
            qs = qs.exclude(pk=self.pk)
        return qs

    def clean(self):
        super().clean()
        if self.hora_inicio and self.hora_fim and self.hora_fim <= self.hora_inicio:
            raise ValidationError(
                {"hora_fim": "O horário de término deve ser posterior ao horário de início."}
            )
        if self.jogo_id and not self.jogo.ativo and self.status == StatusReserva.ATIVA:
            raise ValidationError(
                {"jogo": "Este exemplar está inativo para novas reservas no momento."}
            )
