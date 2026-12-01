"""
Cria dados de exemplo para demonstrar o sistema.

    python manage.py popular_exemplo                    # banco vazio: cria tudo
    python manage.py popular_exemplo --atualizar-senhas # só troca as senhas dos usuários de exemplo

Cada nível de acesso tem a sua senha, definida em SENHAS_EXEMPLO (veja o README).
São senhas de demonstração: nunca use em produção. O comando se recusa a rodar
com DEBUG=False, a não ser com --forcar.
"""

from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from academico.models import Curso, Disciplina, Turma
from contas.models import Usuario
from conselho import arquivo_txt
from conselho.models import Ficha, Periodo, Vinculo

# Uma senha por nível de acesso. Todos os usuários de exemplo do mesmo nível usam a mesma.
SENHAS_EXEMPLO = {
    'coordenacao': 'Coord#msVU258',
    'professor': 'Prof#Xtsg662',
    'lider': 'Lider#BtsF556',
}

# Conta sugerida de cada nível para demonstrar o sistema.
CONTAS_PRINCIPAIS = {
    'coordenacao': 'coord',
    'professor': 'prof001',  # recebeu problemas em duas turmas com ficha enviada
    'lider': 'aluno002',     # ficha em rascunho, dá para continuar e enviar
}

PROFESSORES = [
    ('prof001', 'Ana', 'Ribeiro'), ('prof002', 'Carlos', 'Moura'),
    ('prof003', 'Fernanda', 'Lima'), ('prof004', 'José', 'Almeida'),
    ('prof005', 'Marta', 'Sousa'), ('prof006', 'Paulo', 'Nunes'),
]

CURSOS = [
    ('Técnico em Informática (Integrado)', Curso.Nivel.MEDIO_TECNICO, Turma.Regime.ANUAL,
     ['1º Ano A', '2º Ano A', '3º Ano A'],
     ['Matemática', 'Língua Portuguesa', 'Física', 'Programação', 'Banco de Dados']),
    ('Licenciatura em Matemática', Curso.Nivel.SUPERIOR, Turma.Regime.SEMESTRAL,
     ['Módulo II', 'Módulo IV'],
     ['Cálculo I', 'Geometria Analítica', 'Didática', 'Álgebra Linear']),
]

# Fichas de exemplo: (índice da turma, enviar?, problemas).
# Cada problema é (disciplina, descrição); disciplina None = "Geral da turma".
# O professor vem do vínculo da disciplina na turma. Lista vazia = turma sem problemas.
FICHAS_EXEMPLO = [
    (0, True, [
        ('Matemática', 'Explica o conteúdo muito rápido e não dá tempo de copiar. '
                       'A turma pediu mais exercícios antes da prova.'),
        ('Física', 'Faltou em três aulas seguidas sem aviso e o conteúdo da prova ficou atrasado.'),
        (None, 'Três provas marcadas na mesma semana (Matemática, Física e Língua Portuguesa).'),
    ]),
    (1, False, [  # rascunho: o líder ainda pode continuar e enviar
        (None, 'O ar-condicionado da sala está quebrado desde o início do bimestre.'),
    ]),
    (2, True, []),
    (3, True, [
        ('Álgebra Linear', 'As notas da primeira avaliação ainda não foram lançadas no SUAP.'),
    ]),
]


class Command(BaseCommand):
    help = 'Cria usuários, turmas, um período aberto e fichas de exemplo.'

    def add_arguments(self, parser):
        parser.add_argument('--forcar', action='store_true', help='Roda mesmo com DEBUG=False.')
        parser.add_argument(
            '--atualizar-senhas', action='store_true',
            help='Não cria nada: só aplica SENHAS_EXEMPLO aos usuários de exemplo que já existem.',
        )

    @transaction.atomic
    def handle(self, *args, **opcoes):
        if not settings.DEBUG and not opcoes['forcar']:
            raise CommandError('DEBUG=False: isto parece produção. Use --forcar se tiver certeza.')
        if opcoes['atualizar_senhas']:
            self._atualizar_senhas()
            return
        if Periodo.objects.exists():
            raise CommandError(
                'Já existem períodos cadastrados; o exemplo só roda num banco vazio. '
                'Para só trocar as senhas, use --atualizar-senhas.'
            )

        hoje = timezone.localdate()

        coord = self._usuario('coord', 'Maria', 'Coordenadora', Usuario.Perfil.COORDENACAO)
        professores = [self._usuario(m, n, s, Usuario.Perfil.PROFESSOR) for m, n, s in PROFESSORES]

        periodo = Periodo.objects.create(
            nome=f'{hoje.year}.{1 if hoje.month <= 6 else 2}',
            data_abertura=hoje - timedelta(days=3),
            data_fechamento=hoje + timedelta(days=10),
            data_reuniao=hoje + timedelta(days=14),
        )

        turmas = []
        n_lider = 1
        for nome_curso, nivel, regime, nomes_turmas, nomes_disciplinas in CURSOS:
            curso = Curso.objects.create(nome=nome_curso, nivel=nivel)
            disciplinas = [Disciplina.objects.create(nome=d, curso=curso) for d in nomes_disciplinas]
            for nome_turma in nomes_turmas:
                turma = Turma.objects.create(curso=curso, nome=nome_turma, regime=regime)
                lider = self._usuario(f'aluno{n_lider:03d}', f'Líder {n_lider}', nome_turma,
                                      Usuario.Perfil.LIDER)
                n_lider += 1
                turma.lideres.add(lider)
                for i, disciplina in enumerate(disciplinas):
                    Vinculo.objects.create(
                        periodo=periodo, turma=turma, disciplina=disciplina,
                        professor=professores[(i + len(turmas)) % len(professores)],
                    )
                turmas.append(turma)

        # Três fichas enviadas (uma sem problemas), uma em rascunho e uma sem começar.
        for indice, enviar, problemas in FICHAS_EXEMPLO:
            self._preencher(periodo, turmas[indice], problemas, enviar)

        self.stdout.write(self.style.SUCCESS('Dados de exemplo criados.'))
        self.stdout.write(f'  Período {periodo} aberto até {periodo.data_fechamento:%d/%m/%Y}')
        self.stdout.write(f'  Coordenação: {coord.username}')
        self.stdout.write(f'  Professores: {", ".join(p.username for p in professores)}')
        self.stdout.write(f'  Líderes: aluno001 a aluno{n_lider - 1:03d}')
        self._mostrar_contas_principais()

    def _usuario(self, matricula, nome, sobrenome, perfil):
        usuario = Usuario(username=matricula, first_name=nome, last_name=sobrenome, perfil=perfil)
        usuario.set_password(SENHAS_EXEMPLO[str(perfil)])
        usuario.save()
        return usuario

    def _usuarios_de_exemplo(self):
        matriculas = ['coord'] + [m for m, _n, _s in PROFESSORES]
        return Usuario.objects.filter(
            Q(username__in=matriculas) | Q(username__regex=r'^aluno\d{3}$')
        )

    def _atualizar_senhas(self):
        total = 0
        for usuario in self._usuarios_de_exemplo():
            usuario.set_password(SENHAS_EXEMPLO[usuario.perfil])
            usuario.save(update_fields=['password'])
            total += 1
        if not total:
            raise CommandError('Nenhum usuário de exemplo encontrado. Rode o comando sem opções primeiro.')
        self.stdout.write(self.style.SUCCESS(f'Senhas atualizadas para {total} usuário(s) de exemplo.'))
        self._mostrar_contas_principais()

    def _mostrar_contas_principais(self):
        self.stdout.write('  Login sugerido de cada nível (as senhas estão no README):')
        for perfil, rotulo in Usuario.Perfil.choices:
            self.stdout.write(f'    {rotulo}: {CONTAS_PRINCIPAIS[perfil]}')

    def _preencher(self, periodo, turma, problemas, enviar):
        lider = turma.lideres.first()
        ficha = Ficha(periodo=periodo, turma=turma, atualizada_por=lider)
        vinculos = {
            v.disciplina.nome: v
            for v in turma.vinculos.filter(periodo=periodo).select_related('disciplina', 'professor')
        }
        linhas = []
        for disciplina, descricao in problemas:
            if disciplina is None:
                linhas.append(arquivo_txt.Problema(arquivo_txt.GERAL, '', '', descricao))
            else:
                vinculo = vinculos[disciplina]
                linhas.append(arquivo_txt.Problema(
                    str(vinculo.professor), vinculo.professor.username, disciplina, descricao,
                ))
        ficha.tem_problema = bool(linhas)
        ficha.relatorio_txt = arquivo_txt.gerar(ficha, ficha.tem_problema, linhas)
        ficha.save()
        if enviar:
            ficha.enviar(lider)
