from django import forms
from reservas.models import JogoTabuleiro, Reserva


class JogoTabuleiroForm(forms.ModelForm):
    class Meta:
        model = JogoTabuleiro
        fields = [
            "nome",
            "codigo_exemplar",
            "categoria",
            "min_jogadores",
            "max_jogadores",
            "valor_hora",
        ]
        widgets = {
            "nome": forms.TextInput(
                attrs={"placeholder": "Ex: Catan - O Jogo", "class": "form-control"}
            ),
            "codigo_exemplar": forms.TextInput(
                attrs={"placeholder": "Ex: LUD-007", "class": "form-control"}
            ),
            "categoria": forms.Select(attrs={"class": "form-select"}),
            "min_jogadores": forms.NumberInput(
                attrs={"min": 1, "max": 20, "class": "form-control"}
            ),
            "max_jogadores": forms.NumberInput(
                attrs={"min": 1, "max": 20, "class": "form-control"}
            ),
            "valor_hora": forms.NumberInput(
                attrs={"step": "0.50", "min": "0", "class": "form-control"}
            ),
        }

    def clean(self):
        cleaned = super().clean()
        min_j = cleaned.get("min_jogadores")
        max_j = cleaned.get("max_jogadores")
        if min_j and max_j and max_j < min_j:
            self.add_error(
                "max_jogadores",
                "O número máximo de jogadores não pode ser menor que o mínimo.",
            )
        return cleaned


class ReservaForm(forms.ModelForm):
    class Meta:
        model = Reserva
        fields = [
            "jogo",
            "responsavel",
            "mesa_ou_contato",
            "data",
            "hora_inicio",
            "hora_fim",
        ]
        widgets = {
            "jogo": forms.Select(attrs={"class": "form-select"}),
            "responsavel": forms.TextInput(
                attrs={"placeholder": "Ex: João Silva", "class": "form-control"}
            ),
            "mesa_ou_contato": forms.TextInput(
                attrs={"placeholder": "Ex: Mesa 02 / (11) 99999-1234", "class": "form-control"}
            ),
            "data": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date", "class": "form-control"},
            ),
            "hora_inicio": forms.TimeInput(
                format="%H:%M",
                attrs={"type": "time", "class": "form-control"},
            ),
            "hora_fim": forms.TimeInput(
                format="%H:%M",
                attrs={"type": "time", "class": "form-control"},
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["jogo"].queryset = JogoTabuleiro.objects.filter(ativo=True)
