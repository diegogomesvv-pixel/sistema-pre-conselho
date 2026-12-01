from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

MAX_LIDERES_POR_TURMA = 2


class Curso(models.Model):
    class Nivel(models.TextChoices):
        MEDIO_TECNICO = 'medio_tecnico', 'Ensino médio técnico'
        SUPERIOR = 'superior', 'Ensino superior'

    nome = models.CharField('nome', max_length=150, unique=True)
    nivel = models.CharField('nível', max_length=20, choices=Nivel.choices)
    ativo = models.BooleanField('ativo', default=True)

    class Meta:
        verbose_name = 'curso'
        verbose_name_plural = 'cursos'
        ordering = ['nivel', 'nome']

    def __str__(self):
        return self.nome


class Turma(models.Model):
    class Regime(models.TextChoices):
        ANUAL = 'anual', 'Anual'
        SEMESTRAL = 'semestral', 'Semestral'

    curso = models.ForeignKey(Curso, on_delete=models.PROTECT, related_name='turmas')
    nome = models.CharField(
        'nome', max_length=100,
        help_text='Como a turma é conhecida na escola. Ex.: "3º Ano A" ou "Módulo II".',
    )
    regime = models.CharField('regime', max_length=10, choices=Regime.choices)
    lideres = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        verbose_name='líderes de sala',
        related_name='turmas_lideradas',
        blank=True,
        limit_choices_to={'perfil': 'lider'},
        help_text=f'Até {MAX_LIDERES_POR_TURMA} líderes (líder e vice-líder). '
                  'Todos podem editar a mesma ficha.',
    )
    ativa = models.BooleanField('ativa', default=True)

    class Meta:
        verbose_name = 'turma'
        verbose_name_plural = 'turmas'
        ordering = ['curso__nivel', 'curso__nome', 'nome']
        constraints = [
            models.UniqueConstraint(fields=['curso', 'nome'], name='turma_unica_por_curso'),
        ]

    def __str__(self):
        return f'{self.nome} – {self.curso.nome}'

    @staticmethod
    def validar_lideres(lideres):
        """Usado pelos formulários, já que o limite envolve um campo ManyToMany."""
        lideres = list(lideres)
        if len(lideres) > MAX_LIDERES_POR_TURMA:
            raise ValidationError(f'Uma turma pode ter no máximo {MAX_LIDERES_POR_TURMA} líderes.')
        for usuario in lideres:
            if not usuario.is_lider:
                raise ValidationError(f'{usuario} não tem o perfil de líder de sala.')


class Disciplina(models.Model):
    nome = models.CharField('nome', max_length=150)
    curso = models.ForeignKey(
        Curso, on_delete=models.PROTECT, related_name='disciplinas',
        null=True, blank=True,
        help_text='Deixe em branco para disciplinas comuns a vários cursos.',
    )

    class Meta:
        verbose_name = 'disciplina'
        verbose_name_plural = 'disciplinas'
        ordering = ['nome']
        constraints = [
            models.UniqueConstraint(fields=['nome', 'curso'], name='disciplina_unica_por_curso'),
            models.UniqueConstraint(
                fields=['nome'], condition=models.Q(curso__isnull=True),
                name='disciplina_comum_unica',
            ),
        ]

    def __str__(self):
        return f'{self.nome} ({self.curso})' if self.curso else self.nome
