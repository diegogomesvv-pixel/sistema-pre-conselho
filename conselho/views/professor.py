from django.http import Http404
from django.shortcuts import get_object_or_404, render

from contas.permissoes import professor_requerido

from ..models import Ficha, Periodo, Vinculo
from .util import periodo_escolhido


def problemas_para_o_professor(ficha, professor):
    """O professor vê os problemas apontados sobre ele e os problemas gerais da turma."""
    return [p for p in ficha.problemas() if p.geral or p.matricula == professor.username]


@professor_requerido
def painel(request):
    periodos = Periodo.objects.filter(vinculos__professor=request.user).distinct()
    periodo = periodo_escolhido(request, periodos)

    turmas = {}
    if periodo:
        vinculos = (
            Vinculo.objects
            .filter(professor=request.user, periodo=periodo)
            .select_related('turma__curso', 'disciplina')
        )
        fichas = {
            f.turma_id: f
            for f in Ficha.objects.filter(periodo=periodo, status=Ficha.Status.ENVIADA)
        }
        for vinculo in vinculos:
            ficha = fichas.get(vinculo.turma_id)
            item = turmas.setdefault(vinculo.turma_id, {
                'turma': vinculo.turma,
                'disciplinas': [],
                'ficha': ficha,
                'sobre_mim': sum(1 for p in ficha.problemas() if p.matricula == request.user.username)
                if ficha else 0,
            })
            item['disciplinas'].append(vinculo.disciplina.nome)

    return render(request, 'conselho/professor/painel.html', {
        'periodo': periodo,
        'periodos': periodos,
        'turmas': list(turmas.values()),
    })


@professor_requerido
def ficha(request, ficha_id):
    ficha_atual = get_object_or_404(
        Ficha.objects.select_related('periodo', 'turma__curso'),
        pk=ficha_id, status=Ficha.Status.ENVIADA,
    )
    leciona_na_turma = Vinculo.objects.filter(
        periodo=ficha_atual.periodo, turma=ficha_atual.turma, professor=request.user,
    ).exists()
    if not leciona_na_turma:
        raise Http404
    return render(request, 'conselho/professor/ficha.html', {
        'ficha': ficha_atual,
        'periodo': ficha_atual.periodo,
        'turma': ficha_atual.turma,
        'problemas': problemas_para_o_professor(ficha_atual, request.user),
    })
