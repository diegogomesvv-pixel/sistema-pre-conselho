"""
O relatório de cada ficha é guardado no banco como um arquivo TXT (campo Ficha.relatorio_txt).

Formato: texto separado por tabulação (TAB), uma linha por problema, com uma linha de títulos no topo.
Esse formato abre direto como planilha no Excel, LibreOffice e Google Planilhas, e também dá para ler
no Bloco de Notas. Exemplo:

    Período  Curso        Turma     Nº  Professor       Matrícula do professor  Disciplina  Problema
    2026.2   Informática  1º Ano A  1   Ana Ribeiro     prof001                 Matemática  Explica rápido demais...
    2026.2   Informática  1º Ano A  2   Geral da turma                                      Provas na mesma semana

Quando a turma responde que não está tendo problemas, fica uma linha só, com o aviso no lugar do problema.
"""
from dataclasses import dataclass

COLUNAS = ['Período', 'Curso', 'Turma', 'Nº', 'Professor', 'Matrícula do professor', 'Disciplina', 'Problema']
GERAL = 'Geral da turma'
SEM_PROBLEMA = 'A turma informou que não está tendo problemas.'

# Texto que começa com estes caracteres viraria fórmula ao abrir no Excel.
INICIO_DE_FORMULA = ('=', '+', '-', '@')


@dataclass
class Problema:
    professor: str
    matricula: str
    disciplina: str
    descricao: str
    numero: int = 0

    @property
    def geral(self):
        """Problema da turma em geral, sem professor apontado."""
        return self.professor == GERAL and not self.matricula


def _celula(valor):
    """Uma célula nunca pode ter TAB nem quebra de linha (elas separam colunas e linhas)."""
    linhas = [linha.strip() for linha in str(valor or '').replace('\t', ' ').splitlines()]
    texto = ' / '.join(linha for linha in linhas if linha)
    if texto.startswith(INICIO_DE_FORMULA):
        texto = "'" + texto
    return texto


def _ler_celula(texto):
    if len(texto) > 1 and texto[0] == "'" and texto[1] in INICIO_DE_FORMULA:
        return texto[1:]
    return texto


def _linha(celulas):
    return '\t'.join(_celula(c) for c in celulas)


def gerar(ficha, tem_problema, problemas):
    """Monta o TXT de uma ficha. `tem_problema` é True, False ou None (pergunta ainda sem resposta)."""
    contexto = [ficha.periodo.nome, ficha.turma.curso.nome, ficha.turma.nome]
    linhas = [_linha(COLUNAS)]
    if tem_problema is False:
        linhas.append(_linha(contexto + ['—', '—', '', '—', SEM_PROBLEMA]))
    else:
        for numero, p in enumerate(problemas, start=1):
            linhas.append(_linha(contexto + [numero, p.professor, p.matricula, p.disciplina, p.descricao]))
    return '\n'.join(linhas) + '\n'


def _linhas_de_dados(txt):
    linhas = [linha for linha in (txt or '').splitlines() if linha.strip()]
    if linhas and linhas[0].split('\t')[:len(COLUNAS)] == COLUNAS:
        linhas = linhas[1:]
    return linhas


def ler(txt):
    """Lê os problemas de um TXT gerado por `gerar` (a linha de "sem problemas" não conta)."""
    problemas = []
    for linha in _linhas_de_dados(txt):
        celulas = [_ler_celula(c) for c in linha.split('\t')]
        celulas += [''] * (len(COLUNAS) - len(celulas))
        _periodo, _curso, _turma, numero, professor, matricula, disciplina, descricao = celulas[:len(COLUNAS)]
        if numero.isdigit():
            problemas.append(Problema(professor, matricula, disciplina, descricao, int(numero)))
    return problemas


def juntar(textos):
    """Um TXT só com as fichas de várias turmas (os títulos aparecem uma vez)."""
    linhas = [_linha(COLUNAS)]
    for txt in textos:
        linhas.extend(_linhas_de_dados(txt))
    return '\n'.join(linhas) + '\n'


def para_download(txt):
    """Bytes do arquivo: UTF-8 com BOM e quebra de linha do Windows, para o Excel e o Bloco de Notas."""
    return ('﻿' + txt.replace('\n', '\r\n')).encode('utf-8')
