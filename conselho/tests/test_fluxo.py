from datetime import timedelta
from io import BytesIO

from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from academico.models import Curso, Disciplina, Turma
from contas.models import Usuario
from conselho import arquivo_txt
from conselho.models import Ficha, Periodo, Vinculo


class BaseTeste(TestCase):
    @classmethod
    def setUpTestData(cls):
        hoje = timezone.localdate()
        cls.coord = Usuario.objects.create_user('coord', password='x', perfil='coordenacao')
        cls.prof_a = Usuario.objects.create_user('profa', password='x', perfil='professor',
                                                 first_name='Ana', last_name='Ribeiro')
        cls.prof_b = Usuario.objects.create_user('profb', password='x', perfil='professor',
                                                 first_name='Bruno', last_name='Costa')
        cls.lider = Usuario.objects.create_user('lider1', password='x', perfil='lider')
        cls.outro_lider = Usuario.objects.create_user('lider2', password='x', perfil='lider')

        curso = Curso.objects.create(nome='Informática', nivel='medio_tecnico')
        cls.turma = Turma.objects.create(curso=curso, nome='1º A', regime='anual')
        cls.turma.lideres.add(cls.lider)
        cls.outra_turma = Turma.objects.create(curso=curso, nome='2º A', regime='anual')
        cls.outra_turma.lideres.add(cls.outro_lider)

        cls.periodo = Periodo.objects.create(
            nome='2026.2',
            data_abertura=hoje - timedelta(days=1), data_fechamento=hoje + timedelta(days=5),
        )
        mat = Disciplina.objects.create(nome='Matemática', curso=curso)
        fis = Disciplina.objects.create(nome='Física', curso=curso)
        cls.v_a = Vinculo.objects.create(periodo=cls.periodo, turma=cls.turma, disciplina=mat, professor=cls.prof_a)
        cls.v_b = Vinculo.objects.create(periodo=cls.periodo, turma=cls.turma, disciplina=fis, professor=cls.prof_b)

    def url_ficha(self, turma=None):
        return reverse('conselho:lider_ficha', args=[self.periodo.pk, (turma or self.turma).pk])

    def dados_ficha(self, resposta='sim', problemas=(), acao='rascunho', iniciais=0, apagar=()):
        """POST da ficha: `problemas` é uma lista de (opção do professor, descrição)."""
        dados = {
            'tem_problema': resposta,
            'problema-TOTAL_FORMS': str(len(problemas)),
            'problema-INITIAL_FORMS': str(iniciais),
            'problema-MIN_NUM_FORMS': '0',
            'problema-MAX_NUM_FORMS': '30',
            acao: '',
        }
        for i, (professor, descricao) in enumerate(problemas):
            dados[f'problema-{i}-professor'] = professor
            dados[f'problema-{i}-descricao'] = descricao
            if i in apagar:
                dados[f'problema-{i}-DELETE'] = 'on'
        return dados

    def problemas_completos(self):
        return [
            (str(self.v_a.pk), 'Explica rápido demais'),
            (str(self.v_b.pk), 'Faltou em três aulas'),
            ('geral', 'Provas na mesma semana'),
        ]

    def enviar_ficha_completa(self):
        self.client.force_login(self.lider)
        self.client.post(self.url_ficha(), self.dados_ficha(problemas=self.problemas_completos(), acao='enviar'))
        return Ficha.objects.get(turma=self.turma)


class AcessoPorPerfilTeste(BaseTeste):
    def test_anonimo_vai_para_login(self):
        resposta = self.client.get(reverse('conselho:coordenacao_painel'))
        self.assertRedirects(resposta, reverse('contas:entrar') + '?next=' + reverse('conselho:coordenacao_painel'))

    def test_inicio_redireciona_por_perfil(self):
        for usuario, destino in [
            (self.coord, 'conselho:coordenacao_painel'),
            (self.prof_a, 'conselho:professor_painel'),
            (self.lider, 'conselho:lider_painel'),
        ]:
            self.client.force_login(usuario)
            self.assertRedirects(self.client.get(reverse('inicio')), reverse(destino))

    def test_lider_nao_entra_na_coordenacao(self):
        self.client.force_login(self.lider)
        self.assertEqual(self.client.get(reverse('conselho:coordenacao_painel')).status_code, 403)
        planilha = reverse('conselho:planilha_periodo', args=[self.periodo.pk])
        self.assertEqual(self.client.get(planilha).status_code, 403)

    def test_professor_nao_baixa_arquivos_da_coordenacao(self):
        self.client.force_login(self.prof_a)
        for nome in ['exportar_periodo_txt', 'exportar_periodo_xlsx']:
            with self.subTest(nome=nome):
                url = reverse(f'conselho:{nome}', args=[self.periodo.pk])
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_lider_nao_abre_ficha_de_outra_turma(self):
        self.client.force_login(self.lider)
        self.assertEqual(self.client.get(self.url_ficha(self.outra_turma)).status_code, 404)

    def test_coordenacao_entra_no_grupo_e_no_admin(self):
        self.assertTrue(self.coord.is_staff)
        self.assertTrue(self.coord.groups.filter(name='Coordenação').exists())
        self.client.force_login(self.coord)
        self.assertEqual(self.client.get(reverse('admin:academico_turma_changelist')).status_code, 200)


class FichaLiderTeste(BaseTeste):
    def test_formulario_abre_com_a_pergunta_e_a_lista_de_professores(self):
        self.client.force_login(self.lider)
        resposta = self.client.get(self.url_ficha())
        self.assertContains(resposta, 'A turma está tendo algum problema?')
        self.assertContains(resposta, 'Geral da turma')
        self.assertContains(resposta, 'Ana Ribeiro – Matemática')
        self.assertContains(resposta, 'Adicionar outro problema')

    def test_salvar_rascunho_incompleto(self):
        self.client.force_login(self.lider)
        resposta = self.client.post(self.url_ficha(), self.dados_ficha(problemas=[('', 'Provas difíceis')]))
        self.assertRedirects(resposta, self.url_ficha())
        ficha = Ficha.objects.get(turma=self.turma)
        self.assertEqual(ficha.status, Ficha.Status.RASCUNHO)
        self.assertTrue(ficha.tem_problema)
        [problema] = ficha.problemas()
        self.assertEqual((problema.professor, problema.descricao), ('', 'Provas difíceis'))

    def test_rascunho_sem_resposta_fica_em_branco(self):
        self.client.force_login(self.lider)
        self.client.post(self.url_ficha(), self.dados_ficha(resposta=''))
        ficha = Ficha.objects.get(turma=self.turma)
        self.assertIsNone(ficha.tem_problema)
        self.assertEqual(ficha.problemas(), [])

    def test_enviar_exige_resposta(self):
        self.client.force_login(self.lider)
        resposta = self.client.post(self.url_ficha(), self.dados_ficha(resposta='', acao='enviar'))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'Responda se a turma está tendo algum problema.')
        # Com erro, nada é gravado: nem uma ficha vazia.
        self.assertFalse(Ficha.objects.exists())

    def test_sim_exige_pelo_menos_um_problema(self):
        self.client.force_login(self.lider)
        resposta = self.client.post(self.url_ficha(), self.dados_ficha(problemas=[('', '')], acao='enviar'))
        self.assertContains(resposta, 'descreva pelo menos um problema antes de enviar')
        self.assertFalse(Ficha.objects.filter(status=Ficha.Status.ENVIADA).exists())

    def test_problema_sem_professor_ou_sem_texto_nao_envia(self):
        self.client.force_login(self.lider)
        dados = self.dados_ficha(problemas=[('', 'Algo errado'), ('geral', '')], acao='enviar')
        resposta = self.client.post(self.url_ficha(), dados)
        self.assertContains(resposta, 'Escolha o professor ou')
        self.assertContains(resposta, 'Escreva qual é o problema.')
        self.assertContains(resposta, 'Confira os campos marcados em vermelho.')
        self.assertFalse(Ficha.objects.filter(status=Ficha.Status.ENVIADA).exists())

    def test_enviar_ficha_completa_e_travar(self):
        ficha = self.enviar_ficha_completa()
        self.assertTrue(ficha.enviada)
        self.assertEqual(ficha.enviada_por, self.lider)
        self.assertTrue(ficha.tem_problema)

        a, b, geral = ficha.problemas()
        self.assertEqual((a.numero, a.professor, a.matricula, a.disciplina, a.descricao),
                         (1, 'Ana Ribeiro', 'profa', 'Matemática', 'Explica rápido demais'))
        self.assertEqual(b.matricula, 'profb')
        self.assertTrue(geral.geral)
        self.assertEqual(ficha.total_problemas, 3)
        # O TXT guardado no banco tem a linha de títulos e uma linha por problema, separadas por TAB.
        linhas = ficha.relatorio_txt.splitlines()
        self.assertEqual(linhas[0].split('\t'), arquivo_txt.COLUNAS)
        self.assertEqual(len(linhas), 4)
        self.assertIn('2026.2\tInformática\t1º A\t1\tAna Ribeiro\tprofa\tMatemática\tExplica rápido demais', linhas)

        # Depois de enviada, um novo POST não altera nada.
        self.client.post(self.url_ficha(), self.dados_ficha(problemas=[('geral', 'Mudou')]))
        ficha.refresh_from_db()
        self.assertEqual(ficha.total_problemas, 3)
        self.assertNotIn('Mudou', ficha.relatorio_txt)

    def test_enviar_dizendo_que_nao_tem_problema(self):
        self.client.force_login(self.lider)
        # Mesmo que algum problema tenha ficado escrito, "Não" descarta a lista.
        dados = self.dados_ficha(resposta='nao', problemas=[(str(self.v_a.pk), 'Esquecido')], acao='enviar')
        self.assertRedirects(self.client.post(self.url_ficha(), dados), reverse('conselho:lider_painel'))
        ficha = Ficha.objects.get(turma=self.turma)
        self.assertTrue(ficha.enviada)
        self.assertIs(ficha.tem_problema, False)
        self.assertEqual(ficha.problemas(), [])
        self.assertIn(arquivo_txt.SEM_PROBLEMA, ficha.relatorio_txt)
        self.assertNotIn('Esquecido', ficha.relatorio_txt)

    def test_remover_problema_no_rascunho(self):
        self.client.force_login(self.lider)
        problemas = [(str(self.v_a.pk), 'Primeiro'), ('geral', 'Segundo')]
        self.client.post(self.url_ficha(), self.dados_ficha(problemas=problemas))
        self.client.post(self.url_ficha(), self.dados_ficha(problemas=problemas, iniciais=2, apagar={0}))
        [restante] = Ficha.objects.get(turma=self.turma).problemas()
        self.assertEqual((restante.numero, restante.descricao), (1, 'Segundo'))

    def test_rascunho_volta_preenchido(self):
        self.client.force_login(self.lider)
        self.client.post(self.url_ficha(), self.dados_ficha(problemas=[(str(self.v_b.pk), 'Faltou muito')]))
        resposta = self.client.get(self.url_ficha())
        form = resposta.context['form']
        self.assertEqual(form.resposta, 'sim')
        self.assertEqual(form.problemas.forms[0].initial,
                         {'professor': str(self.v_b.pk), 'descricao': 'Faltou muito'})
        self.assertContains(resposta, 'Faltou muito')

    def test_prazo_encerrado_nao_aceita_ficha(self):
        hoje = timezone.localdate()
        Periodo.objects.filter(pk=self.periodo.pk).update(
            data_abertura=hoje - timedelta(days=10), data_fechamento=hoje - timedelta(days=1))
        self.client.force_login(self.lider)
        self.client.post(self.url_ficha(), self.dados_ficha(problemas=self.problemas_completos(), acao='enviar'))
        self.assertFalse(Ficha.objects.exists())

    def test_ficha_enviada_aparece_como_tabela_para_o_lider(self):
        self.enviar_ficha_completa()
        resposta = self.client.get(self.url_ficha())
        self.assertTemplateUsed(resposta, 'conselho/lider/ficha_ver.html')
        self.assertContains(resposta, 'class="table planilha')
        self.assertContains(resposta, 'Faltou em três aulas')


class ArquivoTxtTeste(BaseTeste):
    def ficha(self):
        return Ficha(periodo=self.periodo, turma=self.turma)

    def test_txt_neutraliza_formulas_tab_e_quebras_de_linha(self):
        problema = arquivo_txt.Problema(arquivo_txt.GERAL, '', '', '=HYPERLINK("x")\nlinha 2\tcom tab')
        txt = arquivo_txt.gerar(self.ficha(), True, [problema])
        linha = txt.splitlines()[1]
        self.assertEqual(len(linha.split('\t')), len(arquivo_txt.COLUNAS))
        self.assertTrue(linha.endswith('\'=HYPERLINK("x") / linha 2 com tab'))
        # Ao ler de volta, o apóstrofo de proteção sai.
        [lido] = arquivo_txt.ler(txt)
        self.assertEqual(lido.descricao, '=HYPERLINK("x") / linha 2 com tab')

    def test_juntar_poe_os_titulos_uma_vez_so(self):
        um = arquivo_txt.gerar(self.ficha(), True, [arquivo_txt.Problema(arquivo_txt.GERAL, '', '', 'A')])
        dois = arquivo_txt.gerar(self.ficha(), False, [])
        linhas = arquivo_txt.juntar([um, dois]).splitlines()
        self.assertEqual(len(linhas), 3)
        self.assertEqual(sum(1 for linha in linhas if linha.startswith('Período\t')), 1)

    def test_download_tem_bom_e_quebra_de_linha_do_windows(self):
        self.assertEqual(arquivo_txt.para_download('a\tb\n'), '﻿a\tb\r\n'.encode('utf-8'))


class ProfessorTeste(BaseTeste):
    def setUp(self):
        self.ficha = self.enviar_ficha_completa()

    def test_professor_ve_so_o_que_e_sobre_ele_e_os_gerais(self):
        self.client.force_login(self.prof_a)
        resposta = self.client.get(reverse('conselho:professor_ficha', args=[self.ficha.pk]))
        self.assertContains(resposta, 'Explica rápido demais')
        self.assertContains(resposta, 'Provas na mesma semana')
        self.assertNotContains(resposta, 'Faltou em três aulas')
        self.assertNotContains(resposta, 'Bruno Costa')

    def test_painel_do_professor_conta_os_problemas_sobre_ele(self):
        self.client.force_login(self.prof_b)
        resposta = self.client.get(reverse('conselho:professor_painel'))
        [item] = resposta.context['turmas']
        self.assertEqual(item['sobre_mim'], 1)
        self.assertContains(resposta, 'problema sobre você')

    def test_professor_sem_vinculo_nao_ve_ficha(self):
        intruso = Usuario.objects.create_user('profc', password='x', perfil='professor')
        self.client.force_login(intruso)
        resposta = self.client.get(reverse('conselho:professor_ficha', args=[self.ficha.pk]))
        self.assertEqual(resposta.status_code, 404)

    def test_professor_nao_ve_rascunho(self):
        self.ficha.reabrir()
        self.client.force_login(self.prof_a)
        resposta = self.client.get(reverse('conselho:professor_ficha', args=[self.ficha.pk]))
        self.assertEqual(resposta.status_code, 404)


class CoordenacaoTeste(BaseTeste):
    def setUp(self):
        self.enviar_ficha_completa()
        self.client.force_login(self.coord)

    def test_painel_conta_entregas_e_problemas(self):
        resposta = self.client.get(reverse('conselho:coordenacao_painel'))
        self.assertEqual(resposta.context['contagem'], {'enviada': 1, 'rascunho': 0, 'nao_iniciada': 1})
        self.assertEqual(resposta.context['problemas_enviados'], 3)
        self.assertEqual(resposta.context['turmas_com_problema'], 1)
        self.assertContains(resposta, reverse('conselho:planilha_periodo', args=[self.periodo.pk]))

    def test_relatorio_mostra_problemas_e_salva_reuniao(self):
        url = reverse('conselho:relatorio_turma', args=[self.periodo.pk, self.turma.pk])
        resposta = self.client.get(url)
        self.assertContains(resposta, 'Explica rápido demais')
        self.assertContains(resposta, 'Faltou em três aulas')
        self.assertContains(resposta, reverse('conselho:exportar_turma_txt', args=[self.periodo.pk, self.turma.pk]))
        resposta = self.client.post(url, {'data': '2026-12-01', 'encaminhamentos': 'Revisar calendário'})
        self.assertRedirects(resposta, url)
        self.assertEqual(self.turma.reunioes.get().encaminhamentos, 'Revisar calendário')

    def test_reabrir_ficha(self):
        self.client.post(reverse('conselho:reabrir_ficha', args=[self.periodo.pk, self.turma.pk]))
        self.assertEqual(Ficha.objects.get(turma=self.turma).status, Ficha.Status.RASCUNHO)

    def test_baixar_txt_do_periodo_e_da_turma(self):
        periodo = self.client.get(reverse('conselho:exportar_periodo_txt', args=[self.periodo.pk]))
        self.assertEqual(periodo['Content-Type'], 'text/plain; charset=utf-8')
        self.assertIn('pre-conselho-2026-2.txt', periodo['Content-Disposition'])
        texto = periodo.content.decode('utf-8-sig')
        self.assertTrue(texto.startswith('Período\tCurso\tTurma'))
        self.assertIn('Explica rápido demais', texto)
        self.assertIn('\r\n', texto)

        turma = self.client.get(reverse('conselho:exportar_turma_txt', args=[self.periodo.pk, self.turma.pk]))
        self.assertIn('Faltou em três aulas', turma.content.decode('utf-8-sig'))

    def test_excel_tem_as_abas_e_os_problemas(self):
        resposta = self.client.get(reverse('conselho:exportar_periodo_xlsx', args=[self.periodo.pk]))
        self.assertTrue(resposta.content.startswith(b'PK'))  # arquivos .xlsx são zip
        planilha = load_workbook(BytesIO(resposta.content))
        self.assertEqual(planilha.sheetnames, ['Resumo', 'Problemas', 'Por professor', 'Reuniões'])
        problemas = [linha for linha in planilha['Problemas'].iter_rows(min_row=2, values_only=True)]
        self.assertEqual(len(problemas), 3)
        self.assertIn('Explica rápido demais', problemas[0])
        turma = self.client.get(reverse('conselho:exportar_turma_xlsx', args=[self.periodo.pk, self.turma.pk]))
        self.assertEqual(turma.status_code, 200)

    def test_excel_nao_transforma_texto_em_formula(self):
        ficha = Ficha.objects.get(turma=self.turma)
        ficha.relatorio_txt = arquivo_txt.gerar(
            ficha, True, [arquivo_txt.Problema(arquivo_txt.GERAL, '', '', '=HYPERLINK("x")')])
        ficha.save()
        resposta = self.client.get(reverse('conselho:exportar_periodo_xlsx', args=[self.periodo.pk]))
        celula = load_workbook(BytesIO(resposta.content))['Problemas']['F2']
        self.assertEqual(celula.value, '=HYPERLINK("x")')
        self.assertEqual(celula.data_type, 's')

    def test_planilha_do_periodo(self):
        # Rascunho de outra turma não entra na planilha.
        Ficha.objects.create(
            periodo=self.periodo, turma=self.outra_turma, tem_problema=True,
            relatorio_txt=arquivo_txt.gerar(
                Ficha(periodo=self.periodo, turma=self.outra_turma), True,
                [arquivo_txt.Problema(arquivo_txt.GERAL, '', '', 'Ainda em rascunho')]),
        )
        resposta = self.client.get(reverse('conselho:planilha_periodo', args=[self.periodo.pk]))
        self.assertContains(resposta, 'Explica rápido demais')
        self.assertNotContains(resposta, 'Ainda em rascunho')
        self.assertEqual(len(resposta.context['itens']), 3)
        self.assertEqual([d['professor'] for d in resposta.context['por_professor']], ['Ana Ribeiro', 'Bruno Costa'])
        self.assertEqual(resposta.context['total_gerais'], 1)
        self.assertEqual(resposta.context['em_rascunho'], 1)


class CadastrosTeste(BaseTeste):
    def test_turma_aceita_no_maximo_dois_lideres(self):
        from django.core.exceptions import ValidationError
        terceiro = Usuario.objects.create_user('lider3', password='x', perfil='lider')
        with self.assertRaises(ValidationError):
            Turma.validar_lideres([self.lider, self.outro_lider, terceiro])
        with self.assertRaises(ValidationError):
            Turma.validar_lideres([self.prof_a])

    def test_grupo_coordenacao_tem_permissoes(self):
        grupo = Group.objects.get(name='Coordenação')
        for codename in ['change_usuario', 'change_turma', 'change_ficha', 'change_periodo']:
            self.assertTrue(grupo.permissions.filter(codename=codename).exists(), codename)
        self.assertTrue(self.coord.has_perm('conselho.change_periodo'))
        self.client.force_login(self.coord)
        url = reverse('admin:conselho_periodo_change', args=[self.periodo.pk])
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_ficha_no_admin_mostra_os_problemas_e_o_txt(self):
        ficha = self.enviar_ficha_completa()
        self.client.force_login(self.coord)
        resposta = self.client.get(reverse('admin:conselho_ficha_change', args=[ficha.pk]))
        self.assertContains(resposta, 'Explica rápido demais')
        self.assertContains(resposta, reverse('conselho:exportar_turma_txt', args=[self.periodo.pk, self.turma.pk]))

    def test_cadastros_usam_o_visual_do_site(self):
        self.client.force_login(self.coord)
        resposta = self.client.get(reverse('admin:index'))
        self.assertContains(resposta, 'css/admin.css')
        self.assertContains(resposta, 'class="topo-site"')
        self.assertContains(resposta, reverse('conselho:coordenacao_painel'))
        self.assertNotContains(resposta, 'id="nav-sidebar"')
        self.assertNotContains(resposta, 'theme-toggle')

    def test_inicio_dos_cadastros_e_um_passo_a_passo(self):
        self.client.force_login(self.coord)
        resposta = self.client.get(reverse('admin:index'))
        self.assertContains(resposta, 'Etapa 1')
        self.assertContains(resposta, reverse('admin:academico_turma_add'))
        self.assertContains(resposta, '2 turmas ativas, todas com líder.')
        # Só a 1ª turma tem professores no período: a outra aparece como pendência.
        self.assertContains(resposta, '1 turma sem professor')
        self.assertContains(resposta, '0 de 2 fichas enviadas')
        # Fichas não têm "Adicionar": quem cria é o líder, no site.
        self.assertNotContains(resposta, reverse('admin:conselho_ficha_add'))

    def test_telas_dos_cadastros_explicam_o_que_fazer(self):
        self.client.force_login(self.coord)
        lista = self.client.get(reverse('admin:academico_turma_changelist'))
        self.assertContains(lista, '<h1>Turmas</h1>', html=True)
        self.assertContains(lista, 'class="ajuda-cadastro"')
        formulario = self.client.get(reverse('admin:academico_turma_change', args=[self.turma.pk]))
        self.assertContains(formulario, 'class="ajuda-cadastro"')
        # A página de cada grupo (/admin/academico/) continua com a lista padrão, sem o guia.
        grupo = self.client.get(reverse('admin:app_list', args=['academico']))
        self.assertNotContains(grupo, 'class="guia"')
