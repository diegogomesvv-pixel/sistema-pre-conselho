"""Planilhas (Excel) e arquivos TXT do pré-conselho, montados a partir do TXT guardado em cada ficha."""

import io

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from academico.models import Turma

from . import arquivo_txt
from .models import Ficha, Reuniao


def _data(valor):
    if valor is None:
        return ''
    if hasattr(valor, 'hour'):
        return timezone.localtime(valor).strftime('%d/%m/%Y %H:%M')
    return valor.strftime('%d/%m/%Y')


# --- Coleta dos dados --------------------------------------------------------

def fichas_do_relatorio(periodo, turma=None):
    """
    Fichas que entram no relatório: do período inteiro, só as enviadas;
    de uma turma só, a ficha dela, mesmo em rascunho.
    """
    fichas = (
        periodo.fichas.select_related('turma__curso', 'enviada_por')
        .order_by('turma__curso__nivel', 'turma__curso__nome', 'turma__nome')
    )
    if turma is not None:
        return list(fichas.filter(turma=turma))
    return list(fichas.filter(status=Ficha.Status.ENVIADA))


def problemas_do_relatorio(periodo, turma=None):
    """Lista de (ficha, problema) na ordem das turmas."""
    return [(ficha, p) for ficha in fichas_do_relatorio(periodo, turma) for p in ficha.problemas()]


def resumo_por_professor(itens):
    """Quantos problemas cada professor recebeu e em quais turmas (sem os "Geral da turma")."""
    resumo = {}
    for ficha, p in itens:
        if p.geral or not p.professor:
            continue
        chave = (p.professor, p.matricula)
        dados = resumo.setdefault(chave, {'professor': p.professor, 'matricula': p.matricula,
                                          'total': 0, 'turmas': []})
        dados['total'] += 1
        if ficha.turma.nome not in dados['turmas']:
            dados['turmas'].append(ficha.turma.nome)
    return sorted(resumo.values(), key=lambda d: (-d['total'], d['professor']))


def txt_do_periodo(periodo):
    """TXT único com as fichas enviadas de todas as turmas do período."""
    return arquivo_txt.juntar(f.relatorio_txt for f in fichas_do_relatorio(periodo))


# --- Abas do Excel -----------------------------------------------------------

def _linhas_resumo(periodo, turma, itens):
    fichas = {f.turma_id: f for f in periodo.fichas.select_related('enviada_por')}
    reunioes = set(periodo.reunioes.values_list('turma_id', flat=True))
    turmas = [turma] if turma else Turma.objects.filter(ativa=True).select_related('curso').prefetch_related('lideres')
    for t in turmas:
        ficha = fichas.get(t.pk)
        if ficha is None:
            problema = ''
        else:
            problema = {True: 'Sim', False: 'Não'}.get(ficha.tem_problema, 'Sem resposta')
        yield [
            t.nome,
            t.curso.nome,
            t.curso.get_nivel_display(),
            ', '.join(str(u) for u in t.lideres.all()),
            ficha.get_status_display() if ficha else 'Não iniciada',
            problema,
            ficha.total_problemas if ficha else '',
            _data(ficha.enviada_em) if ficha else '',
            str(ficha.enviada_por or '') if ficha else '',
            'Sim' if t.pk in reunioes else 'Não',
        ]


def _linhas_problemas(periodo, turma, itens):
    for ficha, p in itens:
        yield [ficha.turma.nome, ficha.turma.curso.nome, p.numero, p.professor or '(não escolhido)',
               p.disciplina, p.descricao]


def _linhas_por_professor(periodo, turma, itens):
    for dados in resumo_por_professor(itens):
        yield [dados['professor'], dados['matricula'], dados['total'], ', '.join(dados['turmas'])]


def _linhas_reunioes(periodo, turma, itens):
    reunioes = Reuniao.objects.filter(periodo=periodo).select_related('turma')
    if turma is not None:
        reunioes = reunioes.filter(turma=turma)
    for r in reunioes:
        yield [r.turma.nome, _data(r.data), r.participantes, r.observacoes, r.encaminhamentos]


ABAS = [
    ('Resumo', ['Turma', 'Curso', 'Nível', 'Líderes', 'Situação da ficha', 'Está tendo problema?',
                'Problemas apontados', 'Enviada em', 'Enviada por', 'Reunião registrada'], _linhas_resumo),
    ('Problemas', ['Turma', 'Curso', 'Nº', 'Professor', 'Disciplina', 'Problema'], _linhas_problemas),
    ('Por professor', ['Professor', 'Matrícula', 'Problemas apontados', 'Turmas'], _linhas_por_professor),
    ('Reuniões', ['Turma', 'Data', 'Participantes', 'Observações', 'Encaminhamentos'], _linhas_reunioes),
]


def planilha(periodo, turma=None):
    itens = problemas_do_relatorio(periodo, turma)
    wb = Workbook()
    wb.remove(wb.active)
    cabecalho_fonte = Font(bold=True, color='FFFFFF')
    cabecalho_fundo = PatternFill('solid', fgColor='1B7A33')

    for titulo, cabecalho, gerador in ABAS:
        ws = wb.create_sheet(titulo)
        ws.append(cabecalho)
        for celula in ws[1]:
            celula.font = cabecalho_fonte
            celula.fill = cabecalho_fundo
            celula.alignment = Alignment(vertical='center', wrap_text=True)
        larguras = [len(c) for c in cabecalho]
        for linha in gerador(periodo, turma, itens):
            linha = [ILLEGAL_CHARACTERS_RE.sub('', v) if isinstance(v, str) else v for v in linha]
            ws.append(linha)
            for i, valor in enumerate(linha):
                larguras[i] = max(larguras[i], min(len(str(valor or '')), 70))
        for linha in ws.iter_rows(min_row=2):
            for celula in linha:
                if isinstance(celula.value, str):
                    celula.data_type = 's'  # nunca interpretar texto como fórmula
                    celula.alignment = Alignment(wrap_text=True, vertical='top')
        for i, largura in enumerate(larguras, start=1):
            ws.column_dimensions[get_column_letter(i)].width = largura + 2
        ws.freeze_panes = 'A2'
        ws.auto_filter.ref = ws.dimensions

    arquivo = io.BytesIO()
    wb.save(arquivo)
    return arquivo.getvalue()
