"""Tags dos Cadastros (admin): o guia do início e a caixa de ajuda das listas e formulários."""
from django import template

from conselho.cadastros import ajuda_da_tela, montar_guia

register = template.Library()


@register.simple_tag(takes_context=True)
def guia_cadastros(context):
    return montar_guia(context['request'], context.get('app_list', ()))


@register.inclusion_tag('admin/cadastros/ajuda.html')
def ajuda_cadastro(opts, tela):
    return ajuda_da_tela(opts.label_lower, tela)
