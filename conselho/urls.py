from django.urls import path

from .views import coordenacao, lider, professor

app_name = 'conselho'

urlpatterns = [
    # Líder de sala
    path('lider/', lider.painel, name='lider_painel'),
    path('lider/periodo/<int:periodo_id>/turma/<int:turma_id>/', lider.ficha, name='lider_ficha'),

    # Professor
    path('professor/', professor.painel, name='professor_painel'),
    path('professor/ficha/<int:ficha_id>/', professor.ficha, name='professor_ficha'),

    # Coordenação
    path('coordenacao/', coordenacao.painel, name='coordenacao_painel'),
    path('coordenacao/periodo/<int:periodo_id>/planilha/',
         coordenacao.planilha_periodo, name='planilha_periodo'),
    path('coordenacao/periodo/<int:periodo_id>/turma/<int:turma_id>/',
         coordenacao.relatorio_turma, name='relatorio_turma'),
    path('coordenacao/periodo/<int:periodo_id>/turma/<int:turma_id>/reabrir/',
         coordenacao.reabrir_ficha, name='reabrir_ficha'),
    path('coordenacao/periodo/<int:periodo_id>/turma/<int:turma_id>/exportar.xlsx',
         coordenacao.exportar_turma_xlsx, name='exportar_turma_xlsx'),
    path('coordenacao/periodo/<int:periodo_id>/turma/<int:turma_id>/exportar.txt',
         coordenacao.exportar_turma_txt, name='exportar_turma_txt'),
    path('coordenacao/periodo/<int:periodo_id>/exportar.xlsx',
         coordenacao.exportar_periodo_xlsx, name='exportar_periodo_xlsx'),
    path('coordenacao/periodo/<int:periodo_id>/exportar.txt',
         coordenacao.exportar_periodo_txt, name='exportar_periodo_txt'),
]
