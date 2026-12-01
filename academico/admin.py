from django import forms
from django.contrib import admin

from conselho.models import Vinculo

from .models import Curso, Disciplina, Turma


@admin.register(Curso)
class CursoAdmin(admin.ModelAdmin):
    list_display = ['nome', 'nivel', 'ativo']
    list_filter = ['nivel', 'ativo']
    search_fields = ['nome']


class TurmaForm(forms.ModelForm):
    class Meta:
        model = Turma
        fields = '__all__'

    def clean_lideres(self):
        lideres = self.cleaned_data.get('lideres')
        Turma.validar_lideres(lideres)
        return lideres


class VinculoInline(admin.TabularInline):
    model = Vinculo
    extra = 0
    autocomplete_fields = ['disciplina', 'professor']
    fields = ['periodo', 'disciplina', 'professor']
    verbose_name = 'professor da turma'
    verbose_name_plural = 'Professores da turma (por período)'

    def get_queryset(self, request):
        return super().get_queryset(request).select_related(
            'periodo', 'disciplina', 'professor',
        ).order_by('-periodo__data_abertura', 'disciplina__nome')


@admin.register(Turma)
class TurmaAdmin(admin.ModelAdmin):
    form = TurmaForm
    list_display = ['nome', 'curso', 'regime', 'lideres_display', 'ativa']
    list_filter = ['curso__nivel', 'curso', 'regime', 'ativa']
    search_fields = ['nome', 'curso__nome']
    filter_horizontal = ['lideres']
    inlines = [VinculoInline]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('curso').prefetch_related('lideres')

    @admin.display(description='líderes')
    def lideres_display(self, obj):
        return ', '.join(str(u) for u in obj.lideres.all()) or '—'


@admin.register(Disciplina)
class DisciplinaAdmin(admin.ModelAdmin):
    list_display = ['nome', 'curso']
    list_filter = ['curso']
    search_fields = ['nome']
