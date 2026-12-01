from django.contrib import messages
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from academico.models import Turma
from contas.permissoes import coordenacao_requerida

from .. import arquivo_txt, exportar
from ..forms import ReuniaoForm
from ..models import Ficha, Periodo, Reuniao, Vinculo
from .util import periodo_escolhido

TIPO_XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
TIPO_TXT = 'text/plain; charset=utf-8'


@coordenacao_requerida
def painel(request):
    periodos = Periodo.objects.all()
    periodo = periodo_escolhido(request, periodos)
    if periodo is None:
        return render(request, 'conselho/coordenacao/painel.html', {'periodo': None})

    turmas = (
        Turma.objects.filter(ativa=True)
        .select_related('curso')
        .prefetch_related('lideres')
        .annotate(total_professores=Count('vinculos', filter=Q(vinculos__periodo=periodo)))
    )
    fichas = {f.turma_id: f for f in periodo.fichas.select_related('enviada_por')}
    com_reuniao = set(periodo.reunioes.values_list('turma_id', flat=True))

    linhas = []
    contagem = {'enviada': 0, 'rascunho': 0, 'nao_iniciada': 0}
    problemas_enviados = turmas_com_problema = 0
    for turma in turmas:
        ficha = fichas.get(turma.pk)
        situacao = ficha.status if ficha else 'nao_iniciada'
        contagem[situacao] += 1
        total = ficha.total_problemas if ficha else 0
        if ficha and ficha.enviada and total:
            problemas_enviados += total
            turmas_com_problema += 1
        linhas.append({
            'turma': turma,
            'ficha': ficha,
            'situacao': situacao,
            'problemas': total,
            'reuniao': turma.pk in com_reuniao,
        })

    total_turmas = len(linhas)
    return render(request, 'conselho/coordenacao/painel.html', {
        'periodo': periodo,
        'periodos': periodos,
        'linhas': linhas,
        'contagem': contagem,
        'total': total_turmas,
        'percentual': round(100 * contagem['enviada'] / total_turmas) if total_turmas else 0,
        'problemas_enviados': problemas_enviados,
        'turmas_com_problema': turmas_com_problema,
    })


@coordenacao_requerida
def planilha_periodo(request, periodo_id):
    """Todos os problemas das fichas enviadas, numa tabela com filtros (o TXT aberto como planilha)."""
    periodo = get_object_or_404(Periodo, pk=periodo_id)
    fichas = exportar.fichas_do_relatorio(periodo)
    itens = [(ficha, p) for ficha in fichas for p in ficha.problemas()]
    por_professor = exportar.resumo_por_professor(itens)
    return render(request, 'conselho/coordenacao/planilha.html', {
        'periodo': periodo,
        'itens': itens,
        'por_professor': por_professor,
        'turmas_sem_problema': [f.turma for f in fichas if f.tem_problema is False],
        'total_enviadas': len(fichas),
        'total_turmas': Turma.objects.filter(ativa=True).count(),
        'em_rascunho': periodo.fichas.filter(status=Ficha.Status.RASCUNHO).count(),
        'turmas_filtro': list(dict.fromkeys(ficha.turma.nome for ficha, _p in itens)),
        'professores_filtro': sorted({p.professor for _f, p in itens if p.professor and not p.geral}),
        'total_gerais': sum(1 for _f, p in itens if p.geral),
        'geral': arquivo_txt.GERAL,
    })


@coordenacao_requerida
def relatorio_turma(request, periodo_id, turma_id):
    periodo = get_object_or_404(Periodo, pk=periodo_id)
    turma = get_object_or_404(Turma.objects.select_related('curso'), pk=turma_id)
    tem_professores = Vinculo.objects.filter(periodo=periodo, turma=turma).exists()
    ficha = (
        Ficha.objects.filter(periodo=periodo, turma=turma)
        .select_related('enviada_por', 'atualizada_por').first()
    )
    reuniao = Reuniao.objects.filter(periodo=periodo, turma=turma).first()

    if request.method == 'POST':
        form_reuniao = ReuniaoForm(request.POST, instance=reuniao or Reuniao(periodo=periodo, turma=turma))
        if form_reuniao.is_valid():
            registro = form_reuniao.save(commit=False)
            registro.registrada_por = request.user
            registro.save()
            messages.success(request, 'Registro da reunião salvo.')
            return redirect('conselho:relatorio_turma', periodo_id=periodo.pk, turma_id=turma.pk)
    else:
        form_reuniao = ReuniaoForm(
            instance=reuniao,
            initial=None if reuniao else {'data': periodo.data_reuniao},
        )

    return render(request, 'conselho/coordenacao/relatorio_turma.html', {
        'periodo': periodo,
        'turma': turma,
        'ficha': ficha,
        'problemas': ficha.problemas() if ficha else [],
        'tem_professores': tem_professores,
        'reuniao': reuniao,
        'form_reuniao': form_reuniao,
    })


@coordenacao_requerida
@require_POST
def reabrir_ficha(request, periodo_id, turma_id):
    ficha = get_object_or_404(Ficha, periodo_id=periodo_id, turma_id=turma_id)
    if ficha.enviada:
        ficha.reabrir()
        if ficha.periodo.fichas_abertas:
            messages.success(
                request,
                f'Ficha reaberta. Os líderes podem corrigir até {ficha.periodo.data_fechamento:%d/%m/%Y}.',
            )
        else:
            messages.warning(
                request,
                'Ficha reaberta, mas o prazo do período já terminou. Para o líder conseguir '
                'editar, aumente o prazo final do período em Cadastros.',
            )
    return redirect('conselho:relatorio_turma', periodo_id=periodo_id, turma_id=turma_id)


# --- Arquivos (Excel e TXT) ----------------------------------------------------

def _nome(texto):
    """'2026.2' -> '2026-2' (o slugify sozinho apagaria o ponto)."""
    return slugify(texto.replace('.', '-'))


def _arquivo(conteudo, nome, tipo):
    resposta = HttpResponse(conteudo, content_type=tipo)
    resposta['Content-Disposition'] = f'attachment; filename="{nome}"'
    return resposta


@coordenacao_requerida
def exportar_periodo_xlsx(request, periodo_id):
    periodo = get_object_or_404(Periodo, pk=periodo_id)
    return _arquivo(exportar.planilha(periodo), f'pre-conselho-{_nome(periodo.nome)}.xlsx', TIPO_XLSX)


@coordenacao_requerida
def exportar_periodo_txt(request, periodo_id):
    periodo = get_object_or_404(Periodo, pk=periodo_id)
    return _arquivo(
        arquivo_txt.para_download(exportar.txt_do_periodo(periodo)),
        f'pre-conselho-{_nome(periodo.nome)}.txt',
        TIPO_TXT,
    )


@coordenacao_requerida
def exportar_turma_xlsx(request, periodo_id, turma_id):
    periodo = get_object_or_404(Periodo, pk=periodo_id)
    turma = get_object_or_404(Turma.objects.select_related('curso'), pk=turma_id)
    return _arquivo(
        exportar.planilha(periodo, turma),
        f'pre-conselho-{_nome(periodo.nome)}-{_nome(turma.nome)}.xlsx',
        TIPO_XLSX,
    )


@coordenacao_requerida
def exportar_turma_txt(request, periodo_id, turma_id):
    ficha = get_object_or_404(
        Ficha.objects.select_related('periodo', 'turma'), periodo_id=periodo_id, turma_id=turma_id,
    )
    return _arquivo(
        arquivo_txt.para_download(ficha.relatorio_txt or arquivo_txt.juntar([])),
        f'pre-conselho-{_nome(ficha.periodo.nome)}-{_nome(ficha.turma.nome)}.txt',
        TIPO_TXT,
    )
