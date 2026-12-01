from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm


class BootstrapMixin:
    """Aplica as classes de estilo do Bootstrap em todos os campos do formulário."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            widget = campo.widget
            if isinstance(widget, (forms.RadioSelect, forms.CheckboxSelectMultiple)):
                continue
            if isinstance(widget, forms.CheckboxInput):
                classe = 'form-check-input'
            elif isinstance(widget, forms.Select):
                classe = 'form-select'
            else:
                classe = 'form-control'
            widget.attrs.setdefault('class', classe)


class EntrarForm(BootstrapMixin, AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({
            'autofocus': True, 'placeholder': 'Sua matrícula do SUAP',
        })


class SenhaForm(BootstrapMixin, PasswordChangeForm):
    pass
