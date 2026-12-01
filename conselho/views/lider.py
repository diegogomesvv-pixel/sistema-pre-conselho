from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from contas.permissoes import lider_requerido

from ..forms import FichaForm
from ..models import Ficha, Periodo, Vinculo


@lider_requerido
def painel(request):
    periodo = Periodo.atual()
    turmas = request.user.turmas_lideradas.filter(ativa=True).select_related('curso')
    fichas = {}
    if periodo:
        fichas = {f.turma_id: f for f in Ficha.objects.filter(periodo=periodo, turma__in=turmas)}
    historico = (
        Ficha.objects
        .filter(turma__in=request.user.turmas_lideradas.all())
        .exclude(periodo=periodo)
        .select_related('periodo', 'turma')
    )
    return render(request, 'conselho/lider/painel.html', {
        'periodo': periodo,
        'itens': [{'turma': t, 'ficha': fichas.get(t.pk)} for t in turmas],
        'historico': historico,
    })


@lider_requerido
def ficha(request, periodo_id, turma_id):
    periodo = get_object_or_404(Periodo, pk=periodo_id)
    # Só encontra a turma se o usuário for líder dela.
    turma = get_object_or_404(request.user.turmas_lideradas.select_related('curso'), pk=turma_id)
    vinculos = list(
        Vinculo.objects.filter(periodo=periodo, turma=turma)
        .select_related('disciplina', 'professor')
        .order_by('professor__first_name', 'disciplina__nome')
    )
    ficha_atual = Ficha.objects.filter(periodo=periodo, turma=turma).select_related('periodo', 'turma__curso').first()

    pode_editar = periodo.fichas_abertas and (ficha_atual is None or not ficha_atual.enviada)
    if not pode_editar:
        if ficha_atual is None:
            if periodo.situacao == 'agendado':
                messages.info(request, f'As fichas de {periodo} abrem em {periodo.data_abertura:%d/%m/%Y}.')
            else:
                messages.warning(request, f'O prazo de {periodo} terminou e esta turma não enviou ficha.')
            return redirect('conselho:lider_painel')
        return render(request, 'conselho/lider/ficha_ver.html', {
            'periodo': periodo,
            'turma': turma,
            'ficha': ficha_atual,
            'problemas': ficha_atual.problemas(),
        })

    if request.method == 'POST':
        enviar = 'enviar' in request.POST
        with transaction.atomic():
            ficha_atual, criada = Ficha.objects.select_for_update().get_or_create(periodo=periodo, turma=turma)
            if ficha_atual.enviada:
                messages.warning(request, 'Esta ficha acabou de ser enviada por outro líder da turma.')
                return redirect('conselho:lider_painel')
            form = FichaForm(request.POST, ficha=ficha_atual, vinculos=vinculos, enviar=enviar)
            if form.is_valid():
                form.salvar(request.user)
                if enviar:
                    ficha_atual.enviar(request.user)
                    messages.success(request, 'Ficha enviada! A coordenação já pode ver os problemas da turma.')
                    return redirect('conselho:lider_painel')
                messages.success(
                    request,
                    f'Rascunho salvo. Você pode continuar até {periodo.data_fechamento:%d/%m/%Y}.',
                )
                return redirect('conselho:lider_ficha', periodo_id=periodo.pk, turma_id=turma.pk)
            # Formulário com erro: nada é salvo (nem uma ficha vazia).
            transaction.set_rollback(True)
            if criada:
                ficha_atual = None
    else:
        form = FichaForm(ficha=ficha_atual or Ficha(periodo=periodo, turma=turma), vinculos=vinculos)

    return render(request, 'conselho/lider/ficha_form.html', {
        'periodo': periodo,
        'turma': turma,
        'ficha': ficha_atual,
        'form': form,
        'tem_professores': bool(vinculos),
    })
