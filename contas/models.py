from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models


class UsuarioManager(UserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault('perfil', Usuario.Perfil.COORDENACAO)
        return super().create_superuser(username, email, password, **extra_fields)


class Usuario(AbstractUser):
    """Usuário do sistema. O login (username) é a matrícula do SUAP."""

    class Perfil(models.TextChoices):
        COORDENACAO = 'coordenacao', 'Coordenação'
        PROFESSOR = 'professor', 'Professor(a)'
        LIDER = 'lider', 'Líder de sala'

    username = models.CharField(
        'matrícula SUAP',
        max_length=150,
        unique=True,
        validators=[AbstractUser.username_validator],
        help_text='Use a mesma matrícula do SUAP. Ela será o login no sistema.',
        error_messages={'unique': 'Já existe um usuário com esta matrícula.'},
    )
    perfil = models.CharField(
        'perfil', max_length=20, choices=Perfil.choices, default=Perfil.LIDER,
    )

    objects = UsuarioManager()

    class Meta:
        verbose_name = 'usuário'
        verbose_name_plural = 'usuários'
        ordering = ['first_name', 'last_name']

    def __str__(self):
        return self.get_full_name() or self.username

    def save(self, *args, **kwargs):
        # A coordenação usa o painel administrativo para os cadastros.
        if self.perfil == self.Perfil.COORDENACAO:
            self.is_staff = True
        elif not self.is_superuser:
            self.is_staff = False
        super().save(*args, **kwargs)

    @property
    def is_coordenacao(self):
        return self.is_superuser or self.perfil == self.Perfil.COORDENACAO

    @property
    def is_professor(self):
        return self.perfil == self.Perfil.PROFESSOR

    @property
    def is_lider(self):
        return self.perfil == self.Perfil.LIDER
