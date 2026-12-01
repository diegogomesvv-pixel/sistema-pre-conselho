from ..models import Periodo


def periodo_escolhido(request, periodos=None):
    """Período vindo de ?periodo=<id>; sem escolha, o período atual."""
    periodos = periodos if periodos is not None else Periodo.objects.all()
    escolhido = request.GET.get('periodo', '')
    if escolhido.isdigit():
        periodo = periodos.filter(pk=escolhido).first()
        if periodo:
            return periodo
    atual = Periodo.atual()
    if atual and periodos.filter(pk=atual.pk).exists():
        return atual
    return periodos.first()
