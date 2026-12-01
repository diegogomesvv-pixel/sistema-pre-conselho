"""Mantém o grupo "Coordenação" com as permissões certas e os usuários dentro dele."""

from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.management import create_permissions
from django.contrib.auth.models import Group, Permission
from django.db.models.signals import post_migrate, post_save
from django.dispatch import receiver

NOME_GRUPO_COORDENACAO = 'Coordenação'
APPS_DA_COORDENACAO = ['contas', 'academico', 'conselho']


@receiver(post_migrate)
def configurar_grupo_coordenacao(sender, using=None, **kwargs):
    # Roda uma vez, quando o último app do projeto termina de migrar.
    if sender.label != 'conselho':
        return
    # Este receiver pode rodar antes do que cria as permissões (depende da ordem
    # em que os módulos são importados), então garantimos que elas existam.
    for label in APPS_DA_COORDENACAO:
        create_permissions(apps.get_app_config(label), verbosity=0, using=using or 'default')
    grupo, _ = Group.objects.get_or_create(name=NOME_GRUPO_COORDENACAO)
    grupo.permissions.set(
        Permission.objects.filter(content_type__app_label__in=APPS_DA_COORDENACAO)
    )
    Usuario = get_user_model()
    for usuario in Usuario.objects.filter(perfil=Usuario.Perfil.COORDENACAO):
        usuario.groups.add(grupo)


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def sincronizar_grupo(sender, instance, update_fields=None, **kwargs):
    if update_fields and set(update_fields) <= {'last_login'}:
        return
    grupo = Group.objects.filter(name=NOME_GRUPO_COORDENACAO).first()
    if grupo is None:
        return
    if instance.perfil == instance.Perfil.COORDENACAO:
        instance.groups.add(grupo)
    else:
        instance.groups.remove(grupo)
