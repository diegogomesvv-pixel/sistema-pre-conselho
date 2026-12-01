from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Usuario
from .signals import sincronizar_grupo


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    list_display = ['username', 'get_full_name', 'perfil', 'email', 'is_active']
    list_filter = ['perfil', 'is_active']
    search_fields = ['username', 'first_name', 'last_name', 'email']
    ordering = ['first_name', 'last_name']

    fieldsets = [
        (None, {'fields': ['username', 'password']}),
        ('Dados pessoais', {'fields': ['first_name', 'last_name', 'email']}),
        ('Acesso', {'fields': ['perfil', 'is_active']}),
        ('Permissões avançadas', {
            'classes': ['collapse'],
            'fields': ['is_staff', 'is_superuser', 'groups', 'user_permissions'],
        }),
        ('Datas', {'fields': ['last_login', 'date_joined']}),
    ]
    add_fieldsets = [
        (None, {
            'classes': ['wide'],
            'fields': ['username', 'first_name', 'last_name', 'email', 'perfil',
                       'password1', 'password2'],
        }),
    ]
    readonly_fields = ['last_login', 'date_joined']

    @admin.display(description='nome')
    def get_full_name(self, obj):
        return obj.get_full_name()

    def get_fieldsets(self, request, obj=None):
        fieldsets = super().get_fieldsets(request, obj)
        if obj is not None and not request.user.is_superuser:
            # Só superusuários mexem em permissões avançadas.
            return [fs for fs in fieldsets if fs[0] != 'Permissões avançadas']
        return fieldsets

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        # O formulário pode ter sobrescrito os grupos; o perfil é quem manda.
        sincronizar_grupo(sender=Usuario, instance=form.instance)

    def has_change_permission(self, request, obj=None):
        if obj is not None and obj.is_superuser and not request.user.is_superuser:
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.is_superuser and not request.user.is_superuser:
            return False
        return super().has_delete_permission(request, obj)
