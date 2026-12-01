from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from academico.models import Disciplina, Turma

from . import arquivo_txt


class Periodo(models.Model):
    """Um semestre de pré-conselho, com os prazos das fichas e da reunião."""

    nome = models.CharField('nome', max_length=20, unique=True, help_text='Ex.: 2026.2')
    data_abertura = models.DateField('abertura das fichas')
    data_fechamento = models.DateField('prazo final das fichas')
    data_reuniao = models.DateField('reunião do conselho', null=True, blank=True)

    class Meta:
        verbose_name = 'período'
        verbose_name_plural = 'períodos'
        ordering = ['-data_abertura']

    def __str__(self):
        return self.nome

    def clean(self):
        if self.data_abertura and self.data_fechamento and self.data_fechamento < self.data_abertura:
            raise ValidationError({'data_fechamento': 'O prazo final não pode ser antes da abertura.'})
        if self.data_reuniao and self.data_abertura and self.data_reuniao < self.data_abertura:
            raise ValidationError({'data_reuniao': 'A reunião não pode ser antes da abertura das fichas.'})

    @property
    def situacao(self):
        hoje = timezone.localdate()
        if hoje < self.data_abertura:
            return 'agendado'
        if hoje <= self.data_fechamento:
            return 'aberto'
        return 'encerrado'

    def get_situacao_display(self):
        return {
            'agendado': 'Agendado',
            'aberto': 'Fichas abertas',
            'encerrado': 'Prazo encerrado',
        }[self.situacao]

    @property
    def fichas_abertas(self):
        return self.situacao == 'aberto'

    @classmethod
    def atual(cls):
        """Período aberto; senão o último que já começou; senão o próximo agendado."""
        hoje = timezone.localdate()
        aberto = cls.objects.filter(data_abertura__lte=hoje, data_fechamento__gte=hoje).first()
        if aberto:
            return aberto
        return (
            cls.objects.filter(data_abertura__lte=hoje).first()
            or cls.objects.order_by('data_abertura').first()
        )

    def anterior(self):
        return Periodo.objects.filter(data_abertura__lt=self.data_abertura).first()


class Vinculo(models.Model):
    """Qual professor dá qual disciplina em cada turma, naquele período."""

    periodo = models.ForeignKey(
        Periodo, on_delete=models.CASCADE, related_name='vinculos', verbose_name='período',
    )
    turma = models.ForeignKey(Turma, on_delete=models.PROTECT, related_name='vinculos')
    disciplina = models.ForeignKey(Disciplina, on_delete=models.PROTECT, related_name='vinculos')
    professor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='vinculos',
        limit_choices_to={'perfil': 'professor'},
    )

    class Meta:
        verbose_name = 'professor na turma'
        verbose_name_plural = 'professores nas turmas'
        ordering = ['turma__nome', 'disciplina__nome']
        constraints = [
            models.UniqueConstraint(
                fields=['periodo', 'turma', 'disciplina'], name='vinculo_unico',
            ),
        ]

    def __str__(self):
        return f'{self.disciplina.nome} – {self.professor}'

    def clean(self):
        if self.professor_id and not self.professor.is_professor:
            raise ValidationError({'professor': 'O usuário escolhido não tem o perfil de professor.'})


class Ficha(models.Model):
    """
    Ficha do pré-conselho de uma turma: a pergunta "A turma está tendo algum problema?" e, se sim,
    a lista de problemas (cada um com o professor apontado). A lista fica guardada como um arquivo
    TXT dentro do próprio registro (veja conselho/arquivo_txt.py).
    """

    class Status(models.TextChoices):
        RASCUNHO = 'rascunho', 'Rascunho'
        ENVIADA = 'enviada', 'Enviada'

    periodo = models.ForeignKey(
        Periodo, on_delete=models.PROTECT, related_name='fichas', verbose_name='período',
    )
    turma = models.ForeignKey(Turma, on_delete=models.PROTECT, related_name='fichas')
    status = models.CharField('situação', max_length=10, choices=Status.choices, default=Status.RASCUNHO)
    tem_problema = models.BooleanField(
        'a turma está tendo algum problema?', null=True, blank=True,
        help_text='Vazio enquanto o líder ainda não respondeu.',
    )
    relatorio_txt = models.TextField(
        'relatório (arquivo TXT)', blank=True,
        help_text='Os problemas da ficha em texto separado por tabulação; abre em qualquer planilha.',
    )
    criada_em = models.DateTimeField('criada em', auto_now_add=True)
    atualizada_em = models.DateTimeField('atualizada em', auto_now=True)
    atualizada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='+', verbose_name='atualizada por',
    )
    enviada_em = models.DateTimeField('enviada em', null=True, blank=True)
    enviada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='+', verbose_name='enviada por',
    )

    class Meta:
        verbose_name = 'ficha'
        verbose_name_plural = 'fichas'
        ordering = ['-periodo__data_abertura', 'turma__nome']
        constraints = [
            models.UniqueConstraint(fields=['periodo', 'turma'], name='ficha_unica_por_periodo'),
        ]

    def __str__(self):
        return f'Ficha {self.turma.nome} – {self.periodo}'

    def problemas(self):
        """Lista de problemas lida do TXT guardado (objetos arquivo_txt.Problema)."""
        return arquivo_txt.ler(self.relatorio_txt)

    @property
    def total_problemas(self):
        return len(self.problemas())

    @property
    def enviada(self):
        return self.status == self.Status.ENVIADA

    def pode_editar(self, usuario):
        return (
            not self.enviada
            and self.periodo.fichas_abertas
            and self.turma.lideres.filter(pk=usuario.pk).exists()
        )

    def enviar(self, usuario):
        self.status = self.Status.ENVIADA
        self.enviada_em = timezone.now()
        self.enviada_por = usuario
        self.atualizada_por = usuario
        self.save()

    def reabrir(self):
        self.status = self.Status.RASCUNHO
        self.enviada_em = None
        self.enviada_por = None
        self.save()


class Reuniao(models.Model):
    """Registro da reunião do conselho de uma turma."""

    periodo = models.ForeignKey(
        Periodo, on_delete=models.PROTECT, related_name='reunioes', verbose_name='período',
    )
    turma = models.ForeignKey(Turma, on_delete=models.PROTECT, related_name='reunioes')
    data = models.DateField('data da reunião', null=True, blank=True)
    participantes = models.TextField(
        'participantes', blank=True, help_text='Professores, líderes e coordenação presentes.',
    )
    observacoes = models.TextField('observações', blank=True)
    encaminhamentos = models.TextField(
        'encaminhamentos', blank=True,
        help_text='O que foi decidido e quem ficou responsável.',
    )
    registrada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='+', verbose_name='registrada por',
    )
    atualizada_em = models.DateTimeField('atualizada em', auto_now=True)

    class Meta:
        verbose_name = 'reunião'
        verbose_name_plural = 'reuniões'
        ordering = ['-periodo__data_abertura', 'turma__nome']
        constraints = [
            models.UniqueConstraint(fields=['periodo', 'turma'], name='reuniao_unica_por_periodo'),
        ]

    def __str__(self):
        return f'Reunião {self.turma.nome} – {self.periodo}'
