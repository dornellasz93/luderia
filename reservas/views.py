import logging
import time
from datetime import date

from django.contrib import messages
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from reservas.forms import JogoTabuleiroForm, ReservaForm
from reservas.metrics import (
    JOGOS_CADASTRADOS_TOTAL,
    RESERVAS_CANCELADAS_TOTAL,
    RESERVAS_CONCLUIDAS_TOTAL,
    RESERVAS_CONFLITANTES_TOTAL,
    RESERVAS_CRIADAS_TOTAL,
    atualizar_gauges_acervo,
)
from reservas.models import JogoTabuleiro, Reserva, StatusReserva

logger = logging.getLogger("luderia.reservas")


@require_GET
def dashboard_luderia(request):
    """Página principal da Luderia: acervo, criação de reservas, listagem e painel de testes."""
    filtro_status = request.GET.get("status", "")
    filtro_data = request.GET.get("data", "")

    jogos = JogoTabuleiro.objects.all()
    reservas_qs = Reserva.objects.select_related("jogo").all()

    if filtro_status in StatusReserva.values:
        reservas_qs = reservas_qs.filter(status=filtro_status)
    if filtro_data:
        reservas_qs = reservas_qs.filter(data=filtro_data)

    form_reserva = ReservaForm(initial={"data": date.today().strftime("%Y-%m-%d")})
    form_jogo = JogoTabuleiroForm()

    resumo = {
        "total_jogos": jogos.filter(ativo=True).count(),
        "reservas_ativas": Reserva.objects.filter(status=StatusReserva.ATIVA).count(),
        "reservas_concluidas": Reserva.objects.filter(status=StatusReserva.CONCLUIDA).count(),
        "reservas_canceladas": Reserva.objects.filter(status=StatusReserva.CANCELADA).count(),
    }

    return render(
        request,
        "reservas/index.html",
        {
            "jogos": jogos,
            "reservas": reservas_qs[:50],
            "form_reserva": form_reserva,
            "form_jogo": form_jogo,
            "resumo": resumo,
            "filtro_status": filtro_status,
            "filtro_data": filtro_data,
        },
    )


@require_POST
def cadastrar_jogo(request):
    """Cadastra um novo exemplar de jogo de tabuleiro para aluguel."""
    form_jogo = JogoTabuleiroForm(request.POST)
    if form_jogo.is_valid():
        jogo = form_jogo.save()
        JOGOS_CADASTRADOS_TOTAL.inc()
        atualizar_gauges_acervo()
        logger.info(
            "EVENTO=JOGO_CADASTRADO | codigo=%s | jogo='%s' | categoria=%s | jogadores=%s-%s",
            jogo.codigo_exemplar,
            jogo.nome,
            jogo.categoria,
            jogo.min_jogadores,
            jogo.max_jogadores,
        )
        messages.success(
            request,
            f"Jogo '{jogo.nome} ({jogo.codigo_exemplar})' adicionado ao acervo da Luderia!",
        )
        return redirect("dashboard_luderia")

    for campo, erros in form_jogo.errors.items():
        for erro in erros:
            messages.error(request, f"Erro ao cadastrar jogo ({campo}): {erro}")
    return redirect("dashboard_luderia")


@require_POST
def criar_reserva(request):
    """Cria uma nova reserva validando conflitos de horário para o mesmo exemplar."""
    form = ReservaForm(request.POST)
    if not form.is_valid():
        for campo, erros in form.errors.items():
            for erro in erros:
                messages.error(request, f"Dados inválidos ({campo}): {erro}")
        logger.warning("EVENTO=RESERVA_INVALIDA | motivo='Falha de validacao de formulario'")
        return redirect("dashboard_luderia")

    reserva_candidata: Reserva = form.save(commit=False)

    with transaction.atomic():
        # Bloqueia o exemplar para evitar condição de corrida em reservas simultâneas
        JogoTabuleiro.objects.select_for_update().get(pk=reserva_candidata.jogo_id)
        conflitos = list(reserva_candidata.buscar_conflitos())

        if conflitos:
            conflito = conflitos[0]
            RESERVAS_CONFLITANTES_TOTAL.inc()
            logger.warning(
                "EVENTO=RESERVA_CONFLITANTE | jogo='%s' (%s) | data=%s | horario_solicitado=%s-%s | "
                "responsavel_solicitante='%s' | conflito_reserva_id=%s (%s-%s)",
                reserva_candidata.jogo.nome,
                reserva_candidata.jogo.codigo_exemplar,
                reserva_candidata.data.strftime("%Y-%m-%d"),
                reserva_candidata.hora_inicio.strftime("%H:%M"),
                reserva_candidata.hora_fim.strftime("%H:%M"),
                reserva_candidata.responsavel,
                conflito.pk,
                conflito.hora_inicio.strftime("%H:%M"),
                conflito.hora_fim.strftime("%H:%M"),
            )
            messages.error(
                request,
                f"Conflito de horário! O jogo '{reserva_candidata.jogo}' já está reservado em "
                f"{conflito.data:%d/%m/%Y} das {conflito.hora_inicio:%H:%M} às {conflito.hora_fim:%H:%M} "
                f"(Responsável: {conflito.responsavel}).",
            )
            return redirect("dashboard_luderia")

        reserva_candidata.save()

    RESERVAS_CRIADAS_TOTAL.inc()
    atualizar_gauges_acervo()
    logger.info(
        "EVENTO=RESERVA_CRIADA | id=%s | jogo='%s' (%s) | responsavel='%s' | data=%s | horario=%s-%s",
        reserva_candidata.pk,
        reserva_candidata.jogo.nome,
        reserva_candidata.jogo.codigo_exemplar,
        reserva_candidata.responsavel,
        reserva_candidata.data.strftime("%Y-%m-%d"),
        reserva_candidata.hora_inicio.strftime("%H:%M"),
        reserva_candidata.hora_fim.strftime("%H:%M"),
    )
    messages.success(
        request,
        f"Reserva #{reserva_candidata.pk} confirmada! '{reserva_candidata.jogo.nome}' reservado para "
        f"{reserva_candidata.responsavel} em {reserva_candidata.data:%d/%m/%Y} "
        f"({reserva_candidata.hora_inicio:%H:%M} às {reserva_candidata.hora_fim:%H:%M}).",
    )
    return redirect("dashboard_luderia")


@require_POST
def cancelar_reserva(request, reserva_id: int):
    """Cancela uma reserva ativa liberando o horário do jogo de tabuleiro."""
    reserva = get_object_or_404(Reserva.objects.select_related("jogo"), pk=reserva_id)
    if reserva.status != StatusReserva.ATIVA:
        messages.warning(request, f"A reserva #{reserva.pk} já não está ativa.")
        return redirect("dashboard_luderia")

    reserva.status = StatusReserva.CANCELADA
    reserva.save(update_fields=["status", "atualizado_em"])

    RESERVAS_CANCELADAS_TOTAL.inc()
    atualizar_gauges_acervo()
    logger.info(
        "EVENTO=RESERVA_CANCELADA | id=%s | jogo='%s' (%s) | responsavel='%s' | data=%s | horario=%s-%s",
        reserva.pk,
        reserva.jogo.nome,
        reserva.jogo.codigo_exemplar,
        reserva.responsavel,
        reserva.data.strftime("%Y-%m-%d"),
        reserva.hora_inicio.strftime("%H:%M"),
        reserva.hora_fim.strftime("%H:%M"),
    )
    messages.info(
        request,
        f"Reserva #{reserva.pk} ({reserva.jogo.nome} - {reserva.responsavel}) foi cancelada.",
    )
    return redirect("dashboard_luderia")


@require_POST
def concluir_reserva(request, reserva_id: int):
    """Finaliza uma reserva indicando que o jogo de tabuleiro foi devolvido à Luderia."""
    reserva = get_object_or_404(Reserva.objects.select_related("jogo"), pk=reserva_id)
    if reserva.status != StatusReserva.ATIVA:
        messages.warning(request, f"A reserva #{reserva.pk} já foi encerrada anteriormente.")
        return redirect("dashboard_luderia")

    reserva.status = StatusReserva.CONCLUIDA
    reserva.save(update_fields=["status", "atualizado_em"])

    RESERVAS_CONCLUIDAS_TOTAL.inc()
    atualizar_gauges_acervo()
    logger.info(
        "EVENTO=RESERVA_CONCLUIDA | id=%s | jogo='%s' (%s) | responsavel='%s' | data=%s",
        reserva.pk,
        reserva.jogo.nome,
        reserva.jogo.codigo_exemplar,
        reserva.responsavel,
        reserva.data.strftime("%Y-%m-%d"),
    )
    messages.success(
        request,
        f"Jogo devolvido! Reserva #{reserva.pk} ({reserva.jogo.nome}) finalizada com sucesso.",
    )
    return redirect("dashboard_luderia")


def simular_erro(request):
    """
    Cenário obrigatório de erro (Seção 5):
    Provoca intencionalmente uma falha interna, registra log ERROR sem dados sensíveis,
    retorna HTTP 500 perceptível ao usuário e incrementa métricas de erro no Prometheus/Grafana.
    """
    try:
        raise RuntimeError(
            "Falha simulada na conferência automática de peças e componentes do acervo da Luderia."
        )
    except RuntimeError as exc:
        logger.error(
            "EVENTO=ERRO_APLICACAO | rota=%s | metodo=%s | tipo=%s | detalhe='%s'",
            request.path,
            request.method,
            type(exc).__name__,
            str(exc),
        )
        return render(
            request,
            "reservas/erro_500.html",
            {
                "mensagem_erro": str(exc),
                "codigo": 500,
            },
            status=500,
        )


@require_GET
def simular_lentidao(request):
    """
    Cenário obrigatório de lentidão (Seção 6):
    Aguarda aproximadamente 3 segundos antes de responder para demonstrar latência
    nas métricas de histograma do Prometheus e nos gráficos do Grafana.
    """
    try:
        segundos = float(request.GET.get("segundos", "3.2"))
        segundos = max(0.1, min(segundos, 10.0))
    except ValueError:
        segundos = 3.2

    inicio = time.perf_counter()
    time.sleep(segundos)
    duracao_real = time.perf_counter() - inicio

    logger.warning(
        "EVENTO=OPERACAO_LENTA | rota=%s | duracao_segundos=%.3f | detalhe='Auditoria completa de pecas do acervo'",
        request.path,
        duracao_real,
    )

    return render(
        request,
        "reservas/lentidao.html",
        {
            "duracao_real": f"{duracao_real:.2f}",
            "segundos_solicitados": segundos,
        },
    )


@require_GET
def healthcheck(request):
    """Endpoint simples de verificação de saúde da aplicação."""
    return JsonResponse({"status": "ok", "servico": "luderia-reservas"})


@require_GET
def metrics_view(request):
    """Expõe todas as métricas da aplicação no formato texto compatível com Prometheus."""
    atualizar_gauges_acervo()
    return HttpResponse(generate_latest(), content_type=CONTENT_TYPE_LATEST)


def erro_500_handler(request):
    """Handler global para erros 500 inesperados em produção."""
    logger.error("EVENTO=ERRO_500_INESPERADO | rota=%s", request.path)
    return render(
        request,
        "reservas/erro_500.html",
        {
            "mensagem_erro": "Ocorreu um erro interno inesperado no servidor da Luderia.",
            "codigo": 500,
        },
        status=500,
    )
