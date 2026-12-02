from datetime import date
from django.test import TestCase
from django.urls import reverse

from reservas.metrics import (
    APLICACAO_ERROS_TOTAL,
    RESERVAS_CANCELADAS_TOTAL,
    RESERVAS_CONCLUIDAS_TOTAL,
    RESERVAS_CONFLITANTES_TOTAL,
    RESERVAS_CRIADAS_TOTAL,
)
from reservas.models import CategoriaJogo, JogoTabuleiro, Reserva, StatusReserva


class LuderiaSistemaReservasTests(TestCase):
    def setUp(self):
        self.jogo = JogoTabuleiro.objects.create(
            nome="Catan - O Jogo",
            codigo_exemplar="TEST-001",
            categoria=CategoriaJogo.ESTRATEGIA,
            min_jogadores=3,
            max_jogadores=4,
            valor_hora="18.00",
        )
        self.hoje = date(2026, 12, 10).strftime("%Y-%m-%d")

    def test_fluxo_completo_reserva_e_metricas_negocio(self):
        antes_criadas = RESERVAS_CRIADAS_TOTAL._value.get()

        with self.assertLogs("luderia.reservas", level="INFO") as cm:
            resp = self.client.post(
                reverse("criar_reserva"),
                {
                    "jogo": self.jogo.pk,
                    "responsavel": "João Silva",
                    "mesa_ou_contato": "Mesa 01",
                    "data": self.hoje,
                    "hora_inicio": "14:00",
                    "hora_fim": "16:00",
                },
            )

        self.assertEqual(resp.status_code, 302)
        self.assertEqual(Reserva.objects.count(), 1)
        self.assertEqual(RESERVAS_CRIADAS_TOTAL._value.get(), antes_criadas + 1)
        self.assertTrue(any("EVENTO=RESERVA_CRIADA" in msg for msg in cm.output))

    def test_bloqueio_de_reserva_conflitante_no_mesmo_horario(self):
        Reserva.objects.create(
            jogo=self.jogo,
            responsavel="Maria Oliveira",
            data="2026-12-10",
            hora_inicio="14:00",
            hora_fim="16:00",
        )
        antes_conflitos = RESERVAS_CONFLITANTES_TOTAL._value.get()

        with self.assertLogs("luderia.reservas", level="WARNING") as cm:
            resp = self.client.post(
                reverse("criar_reserva"),
                {
                    "jogo": self.jogo.pk,
                    "responsavel": "Carlos Pereira",
                    "data": self.hoje,
                    "hora_inicio": "15:00",
                    "hora_fim": "17:00",
                },
            )

        self.assertEqual(resp.status_code, 302)
        self.assertEqual(Reserva.objects.count(), 1)
        self.assertEqual(RESERVAS_CONFLITANTES_TOTAL._value.get(), antes_conflitos + 1)
        self.assertTrue(any("EVENTO=RESERVA_CONFLITANTE" in msg for msg in cm.output))

    def test_cancelamento_libera_horario_e_incrementa_metrica(self):
        reserva = Reserva.objects.create(
            jogo=self.jogo,
            responsavel="Ana Costa",
            data="2026-12-10",
            hora_inicio="18:00",
            hora_fim="20:00",
        )
        antes_canceladas = RESERVAS_CANCELADAS_TOTAL._value.get()

        with self.assertLogs("luderia.reservas", level="INFO") as cm:
            self.client.post(reverse("cancelar_reserva", args=[reserva.pk]))

        reserva.refresh_from_db()
        self.assertEqual(reserva.status, StatusReserva.CANCELADA)
        self.assertEqual(RESERVAS_CANCELADAS_TOTAL._value.get(), antes_canceladas + 1)
        self.assertTrue(any("EVENTO=RESERVA_CANCELADA" in msg for msg in cm.output))

        # Novo aluguel no mesmo horário agora deve ser permitido
        self.client.post(
            reverse("criar_reserva"),
            {
                "jogo": self.jogo.pk,
                "responsavel": "Pedro Santos",
                "data": self.hoje,
                "hora_inicio": "18:00",
                "hora_fim": "20:00",
            },
        )
        self.assertEqual(Reserva.objects.filter(status=StatusReserva.ATIVA).count(), 1)

    def test_conclusao_de_reserva_devolucao_jogo(self):
        reserva = Reserva.objects.create(
            jogo=self.jogo,
            responsavel="Lucas Lima",
            data="2026-12-10",
            hora_inicio="10:00",
            hora_fim="12:00",
        )
        antes_concluidas = RESERVAS_CONCLUIDAS_TOTAL._value.get()
        self.client.post(reverse("concluir_reserva", args=[reserva.pk]))
        reserva.refresh_from_db()
        self.assertEqual(reserva.status, StatusReserva.CONCLUIDA)
        self.assertEqual(RESERVAS_CONCLUIDAS_TOTAL._value.get(), antes_concluidas + 1)

    def test_cenario_erro_obrigatorio(self):
        antes_erros = APLICACAO_ERROS_TOTAL._value.get()

        with self.assertLogs("luderia.reservas", level="ERROR") as cm:
            resp = self.client.get(reverse("simular_erro"))

        self.assertEqual(resp.status_code, 500)
        self.assertEqual(APLICACAO_ERROS_TOTAL._value.get(), antes_erros + 1)
        self.assertTrue(any("EVENTO=ERRO_APLICACAO" in msg for msg in cm.output))

    def test_cenario_lentidao_e_exposicao_prometheus_metrics(self):
        with self.assertLogs("luderia.reservas", level="WARNING") as cm:
            resp_lenta = self.client.get(reverse("simular_lentidao") + "?segundos=0.15")
        self.assertEqual(resp_lenta.status_code, 200)
        self.assertTrue(any("EVENTO=OPERACAO_LENTA" in msg for msg in cm.output))

        resp_metrics = self.client.get("/metrics")
        self.assertEqual(resp_metrics.status_code, 200)
        conteudo = resp_metrics.content.decode("utf-8")
        self.assertIn("reservas_criadas_total", conteudo)
        self.assertIn("reservas_conflitantes_total", conteudo)
        self.assertIn("reservas_canceladas_total", conteudo)
        self.assertIn("reservas_concluidas_total", conteudo)
        self.assertIn("aplicacao_erros_total", conteudo)
        self.assertIn("http_request_duration_seconds_bucket", conteudo)

    def test_dashboard_cadastro_jogo_e_seed(self):
        from django.core.management import call_command

        call_command("seed_luderia")
        self.assertGreaterEqual(JogoTabuleiro.objects.count(), 7)

        resp_home = self.client.get(reverse("dashboard_luderia"))
        self.assertEqual(resp_home.status_code, 200)
        self.assertContains(resp_home, "Luderia Dados & Tabuleiros")

        resp_novo_jogo = self.client.post(
            reverse("cadastrar_jogo"),
            {
                "nome": "Carcassonne",
                "codigo_exemplar": "LUD-099",
                "categoria": CategoriaJogo.FAMILIAR,
                "min_jogadores": 2,
                "max_jogadores": 5,
                "valor_hora": "15.00",
            },
        )
        self.assertEqual(resp_novo_jogo.status_code, 302)
        self.assertTrue(JogoTabuleiro.objects.filter(codigo_exemplar="LUD-099").exists())

