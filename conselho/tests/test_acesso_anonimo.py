from django.urls import reverse

from .test_fluxo import BaseTeste


class AcessoSemLoginTeste(BaseTeste):
    """Ninguém vê nada do site sem fazer login."""

    def urls_protegidas(self):
        p, t = self.periodo.pk, self.turma.pk
        return [
            reverse('inicio'),
            reverse('contas:senha'),
            reverse('conselho:lider_painel'),
            reverse('conselho:lider_ficha', args=[p, t]),
            reverse('conselho:professor_painel'),
            reverse('conselho:professor_ficha', args=[1]),
            reverse('conselho:coordenacao_painel'),
            reverse('conselho:relatorio_turma', args=[p, t]),
            reverse('conselho:planilha_periodo', args=[p]),
            reverse('conselho:exportar_periodo_xlsx', args=[p]),
            reverse('conselho:exportar_periodo_txt', args=[p]),
            reverse('conselho:exportar_turma_xlsx', args=[p, t]),
            reverse('conselho:exportar_turma_txt', args=[p, t]),
            reverse('admin:index'),
            reverse('admin:conselho_ficha_changelist'),
        ]

    def test_todas_as_paginas_mandam_para_o_login(self):
        login = reverse('contas:entrar')
        for url in self.urls_protegidas():
            with self.subTest(url=url):
                resposta = self.client.get(url, follow=True)
                self.assertEqual(resposta.request['PATH_INFO'], login)
                self.assertTrue(resposta.redirect_chain)

    def test_endereco_inexistente_nao_mostra_nada_do_sistema(self):
        resposta = self.client.get('/pagina-que-nao-existe/')
        self.assertEqual(resposta.status_code, 404)
        self.assertNotContains(resposta, 'Matemática', status_code=404)

    def test_post_sem_login_nao_altera_nada(self):
        url = reverse('conselho:reabrir_ficha', args=[self.periodo.pk, self.turma.pk])
        resposta = self.client.post(url)
        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(resposta['Location'].startswith(reverse('contas:entrar')))

    def test_tela_de_login_abre(self):
        resposta = self.client.get(reverse('contas:entrar'))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'Não é a senha do SUAP')

    def test_login_do_admin_usa_a_tela_do_site(self):
        resposta = self.client.get('/admin/login/?next=/admin/')
        self.assertRedirects(resposta, reverse('contas:entrar') + '?next=/admin/',
                             fetch_redirect_response=False)

    def test_lider_logado_no_admin_recebe_acesso_negado_sem_loop(self):
        self.client.force_login(self.lider)
        resposta = self.client.get(reverse('admin:index'), follow=True)
        self.assertEqual(resposta.status_code, 403)
        self.assertLess(len(resposta.redirect_chain), 3)

    def test_login_com_senha_errada_mostra_erro(self):
        resposta = self.client.post(reverse('contas:entrar'), {'username': 'lider1', 'password': 'errada'})
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'alert-danger')

    def test_login_correto_leva_ao_painel_do_perfil(self):
        resposta = self.client.post(reverse('contas:entrar'), {'username': 'lider1', 'password': 'x'}, follow=True)
        self.assertEqual(resposta.request['PATH_INFO'], reverse('conselho:lider_painel'))
