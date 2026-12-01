from io import StringIO

from django.contrib.auth import authenticate
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from contas.models import Usuario
from conselho.models import Ficha
from conselho.management.commands.popular_exemplo import CONTAS_PRINCIPAIS, SENHAS_EXEMPLO


class PopularExemploTeste(TestCase):
    def rodar(self, *args):
        call_command('popular_exemplo', '--forcar', *args, stdout=StringIO())

    def test_cada_nivel_entra_com_a_propria_senha(self):
        self.rodar()
        for perfil, login in CONTAS_PRINCIPAIS.items():
            with self.subTest(perfil=perfil):
                usuario = authenticate(username=login, password=SENHAS_EXEMPLO[perfil])
                self.assertIsNotNone(usuario)
                self.assertEqual(usuario.perfil, perfil)

    def test_senha_de_um_nivel_nao_serve_para_outro(self):
        self.rodar()
        self.assertIsNone(authenticate(username='coord', password=SENHAS_EXEMPLO['lider']))
        self.assertIsNone(authenticate(username='aluno002', password=SENHAS_EXEMPLO['coordenacao']))

    def test_senhas_sao_diferentes(self):
        self.assertEqual(len(set(SENHAS_EXEMPLO.values())), len(SENHAS_EXEMPLO))

    def test_atualizar_senhas_nao_apaga_dados(self):
        self.rodar()
        coord = Usuario.objects.get(username='coord')
        coord.set_password('outra-senha-qualquer')
        coord.save()
        total_usuarios = Usuario.objects.count()

        self.rodar('--atualizar-senhas')

        self.assertEqual(Usuario.objects.count(), total_usuarios)
        self.assertIsNotNone(authenticate(username='coord', password=SENHAS_EXEMPLO['coordenacao']))

    def test_atualizar_senhas_sem_exemplo_avisa(self):
        with self.assertRaises(CommandError):
            self.rodar('--atualizar-senhas')

    def test_fichas_de_exemplo_tem_problemas_em_txt(self):
        self.rodar()
        enviadas = Ficha.objects.filter(status=Ficha.Status.ENVIADA)
        self.assertEqual(enviadas.count(), 3)
        self.assertEqual(Ficha.objects.filter(status=Ficha.Status.RASCUNHO).count(), 1)
        self.assertTrue(enviadas.filter(tem_problema=False).exists())
        problemas = [p for ficha in enviadas for p in ficha.problemas()]
        self.assertEqual(len(problemas), 4)
        # A conta de professor sugerida recebe problemas, e há problemas gerais da turma.
        self.assertTrue(any(p.matricula == CONTAS_PRINCIPAIS['professor'] for p in problemas))
        self.assertTrue(any(p.geral for p in problemas))

    def test_nao_roda_duas_vezes(self):
        self.rodar()
        with self.assertRaises(CommandError):
            self.rodar()
