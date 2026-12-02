from django.core.management.base import BaseCommand
from reservas.models import CategoriaJogo, JogoTabuleiro


JOGOS_INICIAIS = [
    {
        "codigo_exemplar": "LUD-001",
        "nome": "Catan - O Jogo",
        "categoria": CategoriaJogo.ESTRATEGIA,
        "min_jogadores": 3,
        "max_jogadores": 4,
        "valor_hora": "18.00",
    },
    {
        "codigo_exemplar": "LUD-002",
        "nome": "Ticket to Ride: Europa",
        "categoria": CategoriaJogo.FAMILIAR,
        "min_jogadores": 2,
        "max_jogadores": 5,
        "valor_hora": "20.00",
    },
    {
        "codigo_exemplar": "LUD-003",
        "nome": "Dixit Odyssey",
        "categoria": CategoriaJogo.PARTY,
        "min_jogadores": 3,
        "max_jogadores": 12,
        "valor_hora": "16.00",
    },
    {
        "codigo_exemplar": "LUD-004",
        "nome": "Pandemic",
        "categoria": CategoriaJogo.COOPERATIVO,
        "min_jogadores": 2,
        "max_jogadores": 4,
        "valor_hora": "17.00",
    },
    {
        "codigo_exemplar": "LUD-005",
        "nome": "Azul",
        "categoria": CategoriaJogo.FAMILIAR,
        "min_jogadores": 2,
        "max_jogadores": 4,
        "valor_hora": "15.00",
    },
    {
        "codigo_exemplar": "LUD-006",
        "nome": "Terraforming Mars",
        "categoria": CategoriaJogo.ESTRATEGIA,
        "min_jogadores": 1,
        "max_jogadores": 5,
        "valor_hora": "25.00",
    },
]


class Command(BaseCommand):
    help = "Popula o acervo inicial da Luderia caso não existam jogos cadastrados."

    def handle(self, *args, **options):
        criados = 0
        for dados in JOGOS_INICIAIS:
            _, created = JogoTabuleiro.objects.get_or_create(
                codigo_exemplar=dados["codigo_exemplar"],
                defaults=dados,
            )
            if created:
                criados += 1

        if criados:
            self.stdout.write(
                self.style.SUCCESS(f"Acervo inicial da Luderia populado com {criados} jogos.")
            )
        else:
            self.stdout.write("Acervo da Luderia já contém os exemplares iniciais.")
