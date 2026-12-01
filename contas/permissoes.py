"""Decorators que liberam cada tela só para o perfil certo."""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def _exige(teste):
    def decorator(view):
        @wraps(view)
        @login_required
        def view_protegida(request, *args, **kwargs):
            if not teste(request.user):
                raise PermissionDenied
            return view(request, *args, **kwargs)
        return view_protegida
    return decorator


coordenacao_requerida = _exige(lambda usuario: usuario.is_coordenacao)
professor_requerido = _exige(lambda usuario: usuario.is_professor)
lider_requerido = _exige(lambda usuario: usuario.is_lider)
