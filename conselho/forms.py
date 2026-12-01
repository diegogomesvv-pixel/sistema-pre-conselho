from django import forms

from contas.forms import BootstrapMixin

from . import arquivo_txt
from .models import Reuniao

MAX_PROBLEMAS = 30
LIMITE_PROBLEMA = 1000
GERAL = 'geral'  # valor da opção "Geral da turma" na lista de professores


class PerguntaForm(forms.Form):
    tem_problema = forms.ChoiceField(
        label='A turma está tendo algum problema?',
        choices=[('nao', 'Não'), ('sim', 'Sim')],
        widget=forms.RadioSelect(attrs={'class': 'btn-check'}),
        required=False,  # só é cobrada no envio; o rascunho pode ficar sem resposta
    )


class ProblemaForm(forms.Form):
    professor = forms.ChoiceField(
        label='Qual professor?', required=False,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    descricao = forms.CharField(
        label='Qual é o problema?', required=False, max_length=LIMITE_PROBLEMA,
        widget=forms.Textarea(attrs={'rows': 3, 'class': 'form-control', 'maxlength': LIMITE_PROBLEMA}),
    )

    def __init__(self, *args, opcoes=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['professor'].choices = [('', 'Escolha o professor...')] + list(opcoes)

    def preenchido(self):
        dados = self.cleaned_data
        return bool(dados.get('professor') or dados.get('descricao', '').strip())


class FichaForm:
    """
    A ficha do líder: a pergunta "A turma está tendo algum problema?" e, se sim, a lista de
    problemas (um formset com professor + descrição). Ao salvar, tudo vira o TXT da ficha.
    """

    prefixo = 'problema'

    def __init__(self, data=None, *, ficha, vinculos, enviar=False):
        self.ficha = ficha
        self.enviar = enviar
        self.vinculos = {str(v.pk): v for v in vinculos}
        self.erros = []
        self.linhas = []

        opcoes = [(GERAL, 'Geral da turma (não é sobre um professor)')] + [
            (pk, f'{v.professor} – {v.disciplina.nome}') for pk, v in self.vinculos.items()
        ]
        inicial = [self._inicial(p) for p in ficha.problemas()] if ficha.pk else []
        resposta = {True: 'sim', False: 'nao'}.get(ficha.tem_problema, '')

        self.pergunta = PerguntaForm(data, initial={'tem_problema': resposta})
        conjunto = forms.formset_factory(
            ProblemaForm, extra=0 if inicial else 1, can_delete=True,
            max_num=MAX_PROBLEMAS, validate_max=True, absolute_max=MAX_PROBLEMAS,
        )
        self.problemas = conjunto(data, initial=inicial, prefix=self.prefixo, form_kwargs={'opcoes': opcoes})

    @property
    def resposta(self):
        """'sim', 'nao' ou '' (para o template saber se mostra a lista de problemas)."""
        if self.pergunta.is_bound:
            return self.pergunta.data.get('tem_problema', '')
        return self.pergunta.initial.get('tem_problema', '')

    def _inicial(self, problema):
        """Converte um problema do TXT de volta para a opção da lista de professores."""
        if problema.geral:
            escolha = GERAL
        else:
            mesmos = [pk for pk, v in self.vinculos.items() if v.professor.username == problema.matricula]
            exatos = [pk for pk in mesmos if self.vinculos[pk].disciplina.nome == problema.disciplina]
            escolha = (exatos or mesmos or [''])[0]
        return {'professor': escolha, 'descricao': problema.descricao}

    def is_valid(self):
        pergunta_ok = self.pergunta.is_valid()
        problemas_ok = self.problemas.is_valid()
        if not (pergunta_ok and problemas_ok):
            self.erros.append('Confira os campos marcados em vermelho.')
            return False

        resposta = self.pergunta.cleaned_data['tem_problema']
        apagados = self.problemas.deleted_forms
        self.linhas = [f for f in self.problemas.forms if f not in apagados and f.preenchido()]

        if self.enviar:
            if not resposta:
                self.pergunta.add_error('tem_problema', 'Responda se a turma está tendo algum problema.')
            elif resposta == 'sim':
                if not self.linhas:
                    self.erros.append('Você marcou "Sim": descreva pelo menos um problema antes de enviar.')
                for f in self.linhas:
                    if not f.cleaned_data.get('professor'):
                        f.add_error('professor', 'Escolha o professor ou "Geral da turma".')
                    if not f.cleaned_data.get('descricao', '').strip():
                        f.add_error('descricao', 'Escreva qual é o problema.')

        com_erro = self.pergunta.errors or any(f.errors for f in self.linhas)
        if com_erro and not self.erros:
            self.erros.append('Confira os campos marcados em vermelho.')
        return not self.erros

    def _problema(self, dados):
        escolha = dados.get('professor')
        descricao = dados.get('descricao', '').strip()
        if escolha == GERAL:
            return arquivo_txt.Problema(arquivo_txt.GERAL, '', '', descricao)
        vinculo = self.vinculos.get(escolha)
        if vinculo:
            return arquivo_txt.Problema(
                str(vinculo.professor), vinculo.professor.username, vinculo.disciplina.nome, descricao,
            )
        return arquivo_txt.Problema('', '', '', descricao)  # rascunho com o professor ainda sem escolher

    def salvar(self, usuario):
        tem_problema = {'sim': True, 'nao': False}.get(self.pergunta.cleaned_data['tem_problema'])
        problemas = [] if tem_problema is False else [self._problema(f.cleaned_data) for f in self.linhas]
        ficha = self.ficha
        ficha.tem_problema = tem_problema
        ficha.relatorio_txt = arquivo_txt.gerar(ficha, tem_problema, problemas)
        ficha.atualizada_por = usuario
        ficha.save()
        return ficha


class ReuniaoForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Reuniao
        fields = ['data', 'participantes', 'observacoes', 'encaminhamentos']
        widgets = {
            'data': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'participantes': forms.Textarea(attrs={'rows': 2}),
            'observacoes': forms.Textarea(attrs={'rows': 4}),
            'encaminhamentos': forms.Textarea(attrs={'rows': 4}),
        }
