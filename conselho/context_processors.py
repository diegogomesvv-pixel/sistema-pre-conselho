from django.conf import settings


def sistema(request):
    return {'NOME_INSTITUICAO': settings.NOME_INSTITUICAO}
