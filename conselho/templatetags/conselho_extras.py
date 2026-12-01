from django import template

register = template.Library()


SITUACOES = {
    'enviada': ('Enviada', 'success', 'bi-check-circle-fill'),
    'rascunho': ('Em rascunho', 'warning', 'bi-pencil-fill'),
    'nao_iniciada': ('Não iniciada', 'secondary', 'bi-circle'),
}


@register.inclusion_tag('conselho/_badge_situacao.html')
def badge_situacao(situacao):
    rotulo, cor, icone = SITUACOES.get(situacao, SITUACOES['nao_iniciada'])
    return {'rotulo': rotulo, 'cor': cor, 'icone': icone}
