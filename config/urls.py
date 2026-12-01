from django.contrib import admin
from django.urls import include, path

from contas.views import entrar_admin, inicio

admin.site.site_header = 'Pré-Conselho · Cadastros'
admin.site.site_title = 'Pré-Conselho'
admin.site.index_title = 'Cadastros da coordenação'
admin.site.site_url = '/'
# Sem a barra lateral do admin: a navegação é pelo menu do site e pelo caminho (breadcrumbs).
admin.site.enable_nav_sidebar = False

urlpatterns = [
    path('', inicio, name='inicio'),
    path('conta/', include('contas.urls')),
    path('', include('conselho.urls')),
    path('admin/login/', entrar_admin),  # antes do admin, para substituir o login dele
    path('admin/', admin.site.urls),
]
