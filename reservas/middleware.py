import logging
import time
from django.urls import resolve, Resolver404

from reservas.metrics import (
    APLICACAO_ERROS_TOTAL,
    HTTP_ERRORS_BY_ENDPOINT,
    HTTP_REQUEST_DURATION_SECONDS,
    HTTP_REQUESTS_TOTAL,
)

logger = logging.getLogger("luderia.http")

IGNORED_PATHS = ("/metrics", "/metrics/", "/favicon.ico")


def _resolver_endpoint(path: str) -> str:
    try:
        match = resolve(path)
        route = match.route or "/"
        if not route.startswith("/"):
            route = "/" + route
        return route
    except Resolver404:
        return "/rota-nao-encontrada"


class PrometheusObservabilityMiddleware:
    """
    Middleware responsável por medir latência (tempo de resposta),
    contabilizar requisições HTTP e registrar erros 5xx da aplicação.
    Ignora /metrics para não diluir os indicadores de latência de negócio.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path in IGNORED_PATHS or request.path.startswith("/static/"):
            return self.get_response(request)

        inicio = time.perf_counter()
        endpoint = _resolver_endpoint(request.path)
        method = request.method

        try:
            response = self.get_response(request)
            status_code = str(response.status_code)
        except Exception as exc:
            duracao = time.perf_counter() - inicio
            HTTP_REQUEST_DURATION_SECONDS.labels(
                method=method, endpoint=endpoint
            ).observe(duracao)
            HTTP_REQUESTS_TOTAL.labels(
                method=method, endpoint=endpoint, status="500"
            ).inc()
            APLICACAO_ERROS_TOTAL.inc()
            HTTP_ERRORS_BY_ENDPOINT.labels(
                method=method, endpoint=endpoint, status="500"
            ).inc()
            logger.error(
                "Excecao nao tratada em %s %s | duracao=%.3fs | erro=%s: %s",
                method,
                request.path,
                duracao,
                type(exc).__name__,
                str(exc),
            )
            raise

        duracao = time.perf_counter() - inicio
        HTTP_REQUEST_DURATION_SECONDS.labels(
            method=method, endpoint=endpoint
        ).observe(duracao)
        HTTP_REQUESTS_TOTAL.labels(
            method=method, endpoint=endpoint, status=status_code
        ).inc()

        if response.status_code >= 500:
            APLICACAO_ERROS_TOTAL.inc()
            HTTP_ERRORS_BY_ENDPOINT.labels(
                method=method, endpoint=endpoint, status=status_code
            ).inc()

        return response
