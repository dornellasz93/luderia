from prometheus_client import Counter, Gauge, Histogram

# Métricas customizadas de negócio (Luderia - Aluguel de Jogos de Tabuleiro)
RESERVAS_CRIADAS_TOTAL = Counter(
    "reservas_criadas_total",
    "Total acumulado de reservas de jogos de tabuleiro criadas com sucesso",
)

RESERVAS_CANCELADAS_TOTAL = Counter(
    "reservas_canceladas_total",
    "Total acumulado de reservas de jogos canceladas",
)

RESERVAS_CONFLITANTES_TOTAL = Counter(
    "reservas_conflitantes_total",
    "Total acumulado de tentativas de reservas bloqueadas por conflito de horario",
)

RESERVAS_CONCLUIDAS_TOTAL = Counter(
    "reservas_concluidas_total",
    "Total acumulado de reservas concluidas (jogos devolvidos)",
)

JOGOS_CADASTRADOS_TOTAL = Counter(
    "jogos_cadastrados_total",
    "Total acumulado de jogos de tabuleiro cadastrados via aplicacao",
)

RESERVAS_ATIVAS_GAUGE = Gauge(
    "luderia_reservas_ativas",
    "Quantidade atual de reservas com status ATIVA",
)

JOGOS_ACERVO_GAUGE = Gauge(
    "luderia_jogos_disponiveis",
    "Quantidade atual de jogos de tabuleiro ativos no acervo da Luderia",
)

# Métricas técnicas HTTP e de disponibilidade/erros/latência
HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total de requisicoes HTTP processadas pela aplicacao",
    ["method", "endpoint", "status"],
)

APLICACAO_ERROS_TOTAL = Counter(
    "aplicacao_erros_total",
    "Total acumulado de erros internos (HTTP 5xx ou excecoes) na aplicacao",
)

HTTP_ERRORS_BY_ENDPOINT = Counter(
    "http_errors_by_endpoint_total",
    "Total de respostas de erro HTTP 5xx agrupadas por rota",
    ["method", "endpoint", "status"],
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "http_request_duration_seconds",
    "Tempo de processamento das requisicoes HTTP da aplicacao em segundos",
    ["method", "endpoint"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 2.5, 3.0, 3.5, 5.0, 10.0),
)


def atualizar_gauges_acervo():
    """Sincroniza os Gauges de estado atual com o banco de dados."""
    from reservas.models import JogoTabuleiro, Reserva, StatusReserva

    try:
        RESERVAS_ATIVAS_GAUGE.set(
            Reserva.objects.filter(status=StatusReserva.ATIVA).count()
        )
        JOGOS_ACERVO_GAUGE.set(JogoTabuleiro.objects.filter(ativo=True).count())
    except Exception:
        # Banco pode ainda não estar migrado durante inicialização
        pass
