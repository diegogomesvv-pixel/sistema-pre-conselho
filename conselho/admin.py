from django.contrib import admin, messages
from django.urls import reverse
from django.utils.html import format_html, format_html_join

from . import arquivo_txt
from .models import Ficha, Periodo, Reuniao, Vinculo

# --- Períodos e professores nas turmas ---------------------------------------


@admin.register(Periodo)
class PeriodoAdmin(admin.ModelAdmin):
    list_display = ['nome', 'situacao_display', 'data_abertura', 'data_fechamento', 'data_reuniao']
    date_hierarchy = 'data_abertura'
    actions = ['copiar_vinculos_anterior']

    @admin.display(description='situação')
    def situacao_display(self, obj):
        return obj.get_situacao_display()

    @admin.action(description='Copiar professores das turmas do período anterior')
    def copiar_vinculos_anterior(self, request, queryset):
        for periodo in queryset:
            anterior = periodo.anterior()
            if anterior is None:
                self.message_user(
                    request, f'{periodo}: não há período anterior para copiar.', messages.WARNING,
                )
                continue
            existentes = set(periodo.vinculos.values_list('turma_id', 'disciplina_id'))
            novos = [
                Vinculo(periodo=periodo, turma_id=v.turma_id,
                        disciplina_id=v.disciplina_id, professor_id=v.professor_id)
                for v in anterior.vinculos.filter(turma__ativa=True)
                if (v.turma_id, v.disciplina_id) not in existentes
            ]
            Vinculo.objects.bulk_create(novos)
            self.message_user(
                request,
                f'{periodo}: {len(novos)} vínculo(s) copiado(s) de {anterior}. '
                'Confira as turmas semestrais, que costumam trocar de professores.',
                messages.SUCCESS,
            )


@admin.register(Vinculo)
class VinculoAdmin(admin.ModelAdmin):
    list_display = ['turma', 'disciplina', 'professor', 'periodo']
    list_filter = ['periodo', 'turma__curso', 'turma']
    search_fields = ['turma__nome', 'disciplina__nome', 'professor__first_name',
                     'professor__last_name', 'professor__username']
    autocomplete_fields = ['turma', 'disciplina', 'professor']
    list_select_related = ['turma', 'disciplina', 'professor', 'periodo']


# --- Fichas e reuniões -------------------------------------------------------

@admin.register(Ficha)
class FichaAdmin(admin.ModelAdmin):
    list_display = ['turma', 'periodo', 'status', 'tem_problema', 'total_problemas_display',
                    'enviada_em', 'enviada_por']
    list_filter = ['periodo', 'status', 'tem_problema', 'turma__curso']
    search_fields = ['turma__nome']
    fields = ['periodo', 'turma', 'status', 'tem_problema', 'problemas_display', 'baixar_txt',
              'criada_em', 'atualizada_em', 'atualizada_por', 'enviada_em', 'enviada_por']
    readonly_fields = fields
    actions = ['reabrir_fichas']
    list_select_related = ['turma', 'periodo', 'enviada_por']

    def has_add_permission(self, request):
        # Fichas são criadas pelos líderes no site.
        return False

    @admin.display(description='problemas')
    def total_problemas_display(self, obj):
        return obj.total_problemas

    @admin.display(description='problemas apontados')
    def problemas_display(self, obj):
        if obj.tem_problema is False:
            return arquivo_txt.SEM_PROBLEMA
        problemas = obj.problemas()
        if not problemas:
            return '—'
        linhas = format_html_join(
            '', '<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>',
            ((p.numero, p.professor or '—', p.disciplina or '—', p.descricao) for p in problemas),
        )
        return format_html(
            '<table><thead><tr><th>Nº</th><th>Professor</th><th>Disciplina</th><th>Problema</th>'
            '</tr></thead><tbody>{}</tbody></table>', linhas,
        )

    @admin.display(description='arquivo TXT')
    def baixar_txt(self, obj):
        url = reverse('conselho:exportar_turma_txt', args=[obj.periodo_id, obj.turma_id])
        return format_html('<a href="{}">Baixar o TXT desta ficha</a> (abre no Excel ou no Bloco de Notas)', url)

    @admin.action(description='Reabrir fichas para o líder corrigir')
    def reabrir_fichas(self, request, queryset):
        total = 0
        for ficha in queryset.filter(status=Ficha.Status.ENVIADA):
            ficha.reabrir()
            total += 1
        self.message_user(request, f'{total} ficha(s) reaberta(s).', messages.SUCCESS)


@admin.register(Reuniao)
class ReuniaoAdmin(admin.ModelAdmin):
    list_display = ['turma', 'periodo', 'data', 'registrada_por', 'atualizada_em']
    list_filter = ['periodo', 'turma__curso']
    search_fields = ['turma__nome', 'encaminhamentos', 'observacoes']
    autocomplete_fields = ['turma']
    readonly_fields = ['registrada_por', 'atualizada_em']

    def save_model(self, request, obj, form, change):
        obj.registrada_por = request.user
        super().save_model(request, obj, form, change)
