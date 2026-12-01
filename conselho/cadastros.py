"""Guia dos Cadastros (admin): textos de ajuda e situação de cada cadastro.

Usado pelo início dos Cadastros (templates/admin/index.html) e pela caixa de ajuda no topo das listas
e formulários (templates/admin/change_list.html e change_form.html), via conselho/templatetags/cadastros.py.

Para mudar uma explicação que a coordenação vê, edite ETAPAS ou DICAS abaixo.
"""
from dataclasses import dataclass

from django.apps import apps
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.db.models import Count
from django.urls import reverse

from academico.models import Curso, Disciplina, Turma

from .models import Ficha, Periodo


@dataclass(frozen=True)
class Item:
    modelo: str            # 'app_label.model_name'
    titulo: str            # nome no cartão do início
    icone: str             # classe do Bootstrap Icons
    resumo: str            # frase do cartão do início
    lista: str             # caixa de ajuda no topo da lista
    formulario: str        # caixa de ajuda no topo do formulário
    rotulo_lista: str = 'Ver e editar'
    atalho: tuple = ()     # (texto do link, nome da URL), opcional


@dataclass(frozen=True)
class Etapa:
    titulo: str
    descricao: str
    itens: tuple


ETAPAS = (
    Etapa(
        'Base da escola',
        'Cadastre uma vez e atualize quando algo mudar: curso novo, troca de líder, professor novo.',
        (
            Item(
                'academico.curso', 'Cursos', 'bi-mortarboard',
                'Os cursos do campus, como Técnico em Informática ou Licenciatura em Matemática.',
                'Cada turma pertence a um curso. Quando um curso deixar de ser oferecido, desmarque '
                '“ativo” em vez de apagar: assim o histórico dos semestres anteriores continua guardado.',
                'Use o nome do curso como aparece no SUAP e escolha o nível (médio técnico ou superior).',
            ),
            Item(
                'contas.usuario', 'Usuários (logins)', 'bi-person-vcard',
                'As contas de quem entra no sistema: coordenação, professores e líderes de sala.',
                'O login de cada pessoa é a matrícula do SUAP. O perfil define o que ela vê: o líder '
                'preenche a ficha da turma, o professor lê só as avaliações das próprias disciplinas e a '
                'coordenação vê tudo. Para tirar o acesso de alguém, desmarque “ativo” em vez de apagar.',
                'Use a matrícula do SUAP como usuário. A senha é só do Pré-Conselho (não é a do SUAP): '
                'crie uma e entregue à pessoa. Escolha o perfil com cuidado, porque é ele que define o '
                'que a pessoa pode ver.',
            ),
            Item(
                'academico.turma', 'Turmas e líderes', 'bi-easel',
                'Cada sala, com o curso, o regime (anual ou semestral) e até 2 líderes.',
                'Os líderes escolhidos em cada turma são os que preenchem a ficha dela. Quando trocar o '
                'líder, edite a turma. Turmas que não existem mais: desmarque “ativa”.',
                'Escolha até 2 líderes (líder e vice). Eles precisam ter o perfil “Líder de sala” em '
                'Usuários. Mais abaixo, em “Professores da turma”, dá para dizer quem dá cada disciplina '
                'nesta turma.',
            ),
            Item(
                'academico.disciplina', 'Disciplinas', 'bi-book',
                'As matérias que os professores dão nas turmas.',
                'Uma disciplina pode ser de um curso ou comum a vários. Deixe o curso em branco para '
                'disciplinas como Língua Portuguesa, que existem em todos os cursos.',
                'Deixe o curso em branco se a disciplina for comum a vários cursos.',
            ),
        ),
    ),
    Etapa(
        'Preparar o semestre',
        'Faça antes de abrir as fichas para os líderes.',
        (
            Item(
                'conselho.periodo', 'Período e prazos', 'bi-calendar-event',
                'O semestre do pré-conselho: quando as fichas abrem, o prazo final e a reunião.',
                'Os líderes só conseguem preencher a ficha entre a abertura e o prazo final. Ao criar um '
                'período novo, marque-o e use a ação “Copiar professores das turmas do período anterior” '
                'para não cadastrar tudo de novo.',
                'Dê um nome curto (ex.: 2026.2) e as datas: abertura das fichas, prazo final e reunião '
                'do conselho.',
            ),
            Item(
                'conselho.vinculo', 'Professores nas turmas', 'bi-person-workspace',
                'Quem dá cada disciplina em cada turma neste período. É a lista que o líder usa para '
                'apontar o professor de um problema.',
                'Os professores cadastrados aqui aparecem na ficha da turma para o líder escolher ao '
                'apontar um problema, e cada professor vê só os problemas sobre ele. Também dá para '
                'cadastrar isso dentro da tela de cada turma.',
                'Escolha o período, a turma, a disciplina e o professor (precisa ter o perfil '
                '“Professor”). Cada disciplina aparece uma vez por turma em cada período.',
            ),
        ),
    ),
    Etapa(
        'Acompanhar',
        'Durante o prazo das fichas e depois da reunião do conselho.',
        (
            Item(
                'conselho.ficha', 'Fichas dos líderes', 'bi-file-earmark-text',
                'Os problemas que os líderes enviaram. Cada ficha fica guardada como um arquivo TXT.',
                'As fichas são criadas e enviadas pelos líderes no site, por isso não há botão de '
                'adicionar. Se um líder precisar corrigir uma ficha enviada, marque-a e use a ação '
                '“Reabrir fichas para o líder corrigir”. Para ler tudo em forma de planilha, use o Painel.',
                'Esta tela só mostra a ficha; nada aqui pode ser editado. O link “Baixar o TXT” entrega o '
                'arquivo da ficha, que abre no Excel ou no Bloco de Notas.',
                rotulo_lista='Acompanhar',
                atalho=('Abrir a planilha de problemas no Painel da coordenação', 'conselho:coordenacao_painel'),
            ),
            Item(
                'conselho.reuniao', 'Reuniões do conselho', 'bi-chat-square-text',
                'O registro da reunião de cada turma: presentes, observações e encaminhamentos.',
                'Também dá para registrar a reunião direto no relatório da turma, no Painel da coordenação.',
                'Anote quem participou, o que foi discutido e os encaminhamentos (o que foi decidido e '
                'quem ficou responsável).',
                atalho=('Abrir o Painel da coordenação', 'conselho:coordenacao_painel'),
            ),
        ),
    ),
)

ITENS = {item.modelo: item for etapa in ETAPAS for item in etapa.itens}

DICAS = (
    ('bi-person-vcard', 'O login de cada pessoa é a matrícula do SUAP. A senha é só do Pré-Conselho: '
                        'crie em Usuários e entregue à pessoa.'),
    ('bi-check2-square', 'As ações em lote ficam no menu “Ação” das listas: marque os itens, escolha '
                         'a ação e clique em “Ir”.'),
    ('bi-arrow-repeat', 'Semestre novo? Crie o período e use a ação “Copiar professores das turmas '
                        'do período anterior”.'),
    ('bi-filetype-txt', 'Cada ficha enviada fica guardada como um arquivo TXT. No Painel dá para ler '
                        'tudo como planilha e baixar o TXT ou o Excel.'),
    ('bi-arrow-counterclockwise', 'Líder enviou a ficha com erro? Em Fichas, marque a ficha e use '
                                  '“Reabrir fichas”.'),
    ('bi-archive', 'Prefira desativar a apagar: o histórico dos semestres anteriores continua guardado.'),
)


# --- Situação de cada cadastro ----------------------------------------------------

@dataclass(frozen=True)
class Situacao:
    nivel: str   # ok, atencao, vazio ou info
    texto: str

    ICONES = {
        'ok': ('bi-check-circle-fill', 'Tudo certo'),
        'atencao': ('bi-exclamation-triangle-fill', 'Precisa de atenção'),
        'vazio': ('bi-circle', 'Ainda vazio'),
        'info': ('bi-info-circle-fill', 'Informação'),
    }

    @property
    def icone(self):
        return self.ICONES[self.nivel][0]

    @property
    def rotulo(self):
        return self.ICONES[self.nivel][1]


def _qtd(numero, singular, plural):
    return f'{numero} {singular if numero == 1 else plural}'


def _data(valor):
    return valor.strftime('%d/%m/%Y')


def _cursos(periodo):
    total = Curso.objects.filter(ativo=True).count()
    if not total:
        return Situacao('vazio', 'Nenhum curso cadastrado ainda.')
    return Situacao('ok', _qtd(total, 'curso ativo', 'cursos ativos') + '.')


def _usuarios(periodo):
    contagem = dict(
        get_user_model().objects.filter(is_active=True)
        .order_by().values_list('perfil').annotate(total=Count('id'))
    )
    professores = contagem.get('professor', 0)
    lideres = contagem.get('lider', 0)
    texto = ' · '.join([
        _qtd(professores, 'professor', 'professores'),
        _qtd(lideres, 'líder', 'líderes'),
        f'{contagem.get("coordenacao", 0)} da coordenação',
    ])
    faltam = [nome for nome, total in [('professores', professores), ('líderes de sala', lideres)]
              if not total]
    if faltam:
        return Situacao('atencao', f'{texto}. Faltam {" e ".join(faltam)}.')
    return Situacao('ok', texto)


def _turmas(periodo):
    ativas = Turma.objects.filter(ativa=True)
    total = ativas.count()
    if not total:
        return Situacao('vazio', 'Nenhuma turma cadastrada ainda.')
    sem_lider = ativas.filter(lideres__isnull=True).count()
    texto = _qtd(total, 'turma ativa', 'turmas ativas')
    if sem_lider:
        return Situacao('atencao', f'{texto} · {sem_lider} sem líder.')
    return Situacao('ok', f'{texto}, todas com líder.')


def _disciplinas(periodo):
    total = Disciplina.objects.count()
    if not total:
        return Situacao('vazio', 'Nenhuma disciplina cadastrada ainda.')
    return Situacao('ok', _qtd(total, 'disciplina cadastrada', 'disciplinas cadastradas') + '.')


def _periodos(periodo):
    if periodo is None:
        return Situacao('vazio', 'Nenhum período cadastrado ainda.')
    if periodo.situacao == 'aberto':
        return Situacao('ok', f'{periodo}: fichas abertas até {_data(periodo.data_fechamento)}.')
    if periodo.situacao == 'agendado':
        return Situacao('info', f'{periodo}: as fichas abrem em {_data(periodo.data_abertura)}.')
    return Situacao('info', f'{periodo}: prazo encerrado em {_data(periodo.data_fechamento)}. '
                            'Crie o próximo período quando chegar a hora.')


def _vinculos(periodo):
    if periodo is None:
        return Situacao('vazio', 'Cadastre um período primeiro.')
    total = periodo.vinculos.count()
    if not total:
        return Situacao('atencao', f'Nenhum professor ligado às turmas em {periodo}.')
    sem_professor = Turma.objects.filter(ativa=True).exclude(vinculos__periodo=periodo).count()
    texto = _qtd(total, 'disciplina com professor', 'disciplinas com professor') + f' em {periodo}'
    if sem_professor:
        return Situacao('atencao', f'{texto} · {_qtd(sem_professor, "turma", "turmas")} sem professor.')
    return Situacao('ok', f'{texto}, todas as turmas com professor.')


def _fichas(periodo):
    if periodo is None:
        return Situacao('vazio', 'As fichas aparecem quando houver um período.')
    turmas = Turma.objects.filter(ativa=True).count()
    enviadas = list(periodo.fichas.filter(status=Ficha.Status.ENVIADA))
    texto = f'{len(enviadas)} de {turmas} fichas enviadas em {periodo}'
    problemas = sum(f.total_problemas for f in enviadas)
    if problemas:
        texto += ' · ' + _qtd(problemas, 'problema apontado', 'problemas apontados')
    return Situacao('ok' if turmas and len(enviadas) >= turmas else 'info', texto + '.')


def _reunioes(periodo):
    if periodo is None:
        return Situacao('vazio', 'As reuniões aparecem quando houver um período.')
    texto = _qtd(periodo.reunioes.count(), 'reunião registrada', 'reuniões registradas') + f' em {periodo}'
    if periodo.data_reuniao:
        texto += f' · conselho marcado para {_data(periodo.data_reuniao)}'
    return Situacao('info', texto + '.')


SITUACOES = {
    'academico.curso': _cursos,
    'contas.usuario': _usuarios,
    'academico.turma': _turmas,
    'academico.disciplina': _disciplinas,
    'conselho.periodo': _periodos,
    'conselho.vinculo': _vinculos,
    'conselho.ficha': _fichas,
    'conselho.reuniao': _reunioes,
}


# --- Montagem do início ----------------------------------------------------------------

def _url_admin(modelo, tela):
    return reverse(f'admin:{modelo._meta.app_label}_{modelo._meta.model_name}_{tela}')


def montar_guia(request, app_list=()):
    """Etapas com os cartões que o usuário pode abrir, a situação de cada um e o período atual."""
    periodo = Periodo.atual()
    etapas, numero = [], 0
    for etapa in ETAPAS:
        cartoes = []
        for item in etapa.itens:
            modelo = apps.get_model(item.modelo)
            model_admin = admin.site._registry.get(modelo)
            if model_admin is None:
                continue
            permissoes = model_admin.get_model_perms(request)
            if not any(permissoes.values()):
                continue
            numero += 1
            cartoes.append({
                'numero': numero,
                'item': item,
                'situacao': SITUACOES[item.modelo](periodo),
                'url_lista': _url_admin(modelo, 'changelist')
                if permissoes.get('change') or permissoes.get('view') else '',
                'url_adicionar': _url_admin(modelo, 'add') if permissoes.get('add') else '',
            })
        if cartoes:
            etapas.append({'etapa': etapa, 'cartoes': cartoes})

    # Cadastros que não estão no guia (ex.: Grupos, que só o superusuário vê).
    outros = [
        modelo for app in app_list for modelo in app['models']
        if modelo['model']._meta.label_lower not in ITENS
    ]

    guia = {'etapas': etapas, 'outros': outros, 'dicas': DICAS, 'periodo': periodo}
    if periodo is not None:
        guia['total_turmas'] = Turma.objects.filter(ativa=True).count()
        guia['fichas_enviadas'] = periodo.fichas.filter(status=Ficha.Status.ENVIADA).count()
    return guia


def ajuda_da_tela(label_lower, tela):
    """Texto da caixa de ajuda do topo de uma lista ('lista') ou de um formulário ('formulario')."""
    item = ITENS.get(label_lower)
    if item is None:
        return {}
    contexto = {'texto': item.lista if tela == 'lista' else item.formulario}
    if item.atalho:
        contexto['atalho_texto'] = item.atalho[0]
        contexto['atalho_url'] = reverse(item.atalho[1])
    return contexto
