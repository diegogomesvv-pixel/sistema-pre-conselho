from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_not_required, login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.urls import reverse, reverse_lazy

from .forms import EntrarForm, SenhaForm


@login_required
def inicio(request):
    """Manda cada usuário para o painel do seu perfil."""
    usuario = request.user
    if usuario.is_coordenacao:
        return redirect('conselho:coordenacao_painel')
    if usuario.is_professor:
        return redirect('conselho:professor_painel')
    return redirect('conselho:lider_painel')


class EntrarView(auth_views.LoginView):
    template_name = 'contas/entrar.html'
    authentication_form = EntrarForm
    redirect_authenticated_user = True


@login_not_required
def entrar_admin(request):
    """
    O painel de cadastros usa a mesma tela de login do site.

    Quem já está logado mas não é da coordenação recebe "acesso negado", em vez
    de voltar para o login (o que criaria um vaivém infinito de redirecionamentos).
    """
    if request.user.is_authenticated:
        raise PermissionDenied
    destino = reverse('contas:entrar')
    consulta = request.META.get('QUERY_STRING', '')
    return redirect(f'{destino}?{consulta}' if consulta else destino)


class SenhaView(auth_views.PasswordChangeView):
    template_name = 'contas/senha.html'
    form_class = SenhaForm
    success_url = reverse_lazy('inicio')

    def form_valid(self, form):
        messages.success(self.request, 'Senha alterada com sucesso.')
        return super().form_valid(form)
