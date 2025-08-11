from django.contrib import admin
from .models import *
from django.utils.html import format_html
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.db.models import Count
from django.contrib.admin import SimpleListFilter
import json
from django.contrib.auth.models import User, Permission
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.urls import reverse
from django.utils.safestring import mark_safe

@admin.register(Community)
class CommunityAdmin(admin.ModelAdmin):
    list_display = ['name', 'created_by', 'created_at']
    list_filter = ['created_at']
    search_fields = ['name', 'description']


class FieldTypeFilter(SimpleListFilter):
    title = 'Field Type'
    parameter_name = 'field_type'

    def lookups(self, request, model_admin):
        return FormField.FIELD_TYPES

    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(field_type=self.value())
        return queryset


class ActiveFormFilter(SimpleListFilter):
    title = 'Active Status'
    parameter_name = 'is_active'

    def lookups(self, request, model_admin):
        return (
            ('1', 'Active'),
            ('0', 'Inactive'),
        )

    def queryset(self, request, queryset):
        if self.value() == '1':
            return queryset.filter(is_active=True)
        if self.value() == '0':
            return queryset.filter(is_active=False)
        return queryset


class FormValidationInline(admin.StackedInline):
    model = FormValidation
    extra = 0
    fields = ['min_value', 'max_value', 'regex_pattern', 'custom_error_message']
    
    def has_add_permission(self, request, obj=None):
        return True
    
    def has_change_permission(self, request, obj=None):
        return True
    
    def has_delete_permission(self, request, obj=None):
        return True


class FormFieldInline(admin.TabularInline):
    model = FormField
    extra = 0
    ordering = ['order', 'id']
    fields = [
        'label', 'field_type', 'placeholder', 'is_required', 
        'min_length', 'max_length', 'order', 'show_in_table', 'options_display'
    ]
    readonly_fields = ['options_display']
    
    def options_display(self, obj):
        if obj.options:
            try:
                options_list = obj.get_options_list()
                if options_list:
                    return format_html(
                        '<div style="max-width: 200px; word-wrap: break-word;">{}</div>',
                        ', '.join(options_list)
                    )
            except:
                return obj.options
        return '-'
    options_display.short_description = 'Options'


class TableColumnInline(admin.TabularInline):
    model = TableColumn
    extra = 0
    ordering = ['order', 'id']
    fields = ['field_label', 'column_name', 'order', 'is_visible']


@admin.register(DynamicForm)
class DynamicFormAdmin(admin.ModelAdmin):
    list_display = [
        'title','participant', 'description_truncated', 'field_count', 'submission_count', 
        'is_active', 'created_at', 'updated_at', 'action_buttons'
    ]
    list_filter = [ActiveFormFilter, 'created_at', 'updated_at']
    search_fields = ['title', 'description']
    ordering = ['-created_at']
    readonly_fields = ['created_at', 'updated_at', 'submission_count', 'field_count']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('title','participant', 'description', 'is_active')
        }),
        ('Statistics', {
            'fields': ('field_count', 'submission_count', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    inlines = [FormFieldInline, TableColumnInline]
    
    actions = ['make_active', 'make_inactive', 'duplicate_forms']
    
    def description_truncated(self, obj):
        if obj.description:
            return obj.description[:50] + '...' if len(obj.description) > 50 else obj.description
        return '-'
    description_truncated.short_description = 'Description'
    
    def field_count(self, obj):
        return obj.fields.count()
    field_count.short_description = 'Fields'
    field_count.admin_order_field = 'fields__count'
    
    def submission_count(self, obj):
        count = obj.submissions.count()
        if count > 0:
            url = reverse('admin:phia_formsubmission_changelist')
            return format_html(
                '<a href="{}?form__id__exact={}">{} submissions</a>',
                url, obj.id, count
            )
        return '0 submissions'
    submission_count.short_description = 'Submissions'
    
    def action_buttons(self, obj):
        return format_html(
            '<a class="button" href="{}">View Submissions</a> '
            '<a class="button" href="{}">Edit Fields</a>',
            reverse('admin:phia_formsubmission_changelist') + f'?form__id__exact={obj.id}',
            reverse('admin:phia_formfield_changelist') + f'?form__id__exact={obj.id}'
        )
    action_buttons.short_description = 'Actions'
    action_buttons.allow_tags = True
    
    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        queryset = queryset.annotate(
            _field_count=Count('fields'),
            _submission_count=Count('submissions')
        )
        return queryset
    
    def make_active(self, request, queryset):
        count = queryset.update(is_active=True)
        self.message_user(request, f'{count} forms were successfully marked as active.')
    make_active.short_description = 'Mark selected forms as active'
    
    def make_inactive(self, request, queryset):
        count = queryset.update(is_active=False)
        self.message_user(request, f'{count} forms were successfully marked as inactive.')
    make_inactive.short_description = 'Mark selected forms as inactive'
    
    def duplicate_forms(self, request, queryset):
        for form in queryset:
           
            new_form = DynamicForm.objects.create(
                title=f"{form.title} (Copy)",
                description=form.description,
                is_active=form.is_active
            )
            
            
            for field in form.fields.all():
                new_field = FormField.objects.create(
                    form=new_form,
                    label=field.label,
                    field_type=field.field_type,
                    placeholder=field.placeholder,
                    options=field.options,
                    is_required=field.is_required,
                    min_length=field.min_length,
                    max_length=field.max_length,
                    order=field.order,
                    show_in_table=field.show_in_table
                )
                
                
                if hasattr(field, 'validation'):
                    FormValidation.objects.create(
                        field=new_field,
                        min_value=field.validation.min_value,
                        max_value=field.validation.max_value,
                        regex_pattern=field.validation.regex_pattern,
                        custom_error_message=field.validation.custom_error_message
                    )
            
            
            for column in form.table_columns.all():
                TableColumn.objects.create(
                    form=new_form,
                    field_label=column.field_label,
                    column_name=column.column_name,
                    order=column.order,
                    is_visible=column.is_visible
                )
        
        self.message_user(request, f'{queryset.count()} forms were successfully duplicated.')
    duplicate_forms.short_description = 'Duplicate selected forms'


@admin.register(FormField)
class FormFieldAdmin(admin.ModelAdmin):
    list_display = [
        'label', 'form', 'field_type', 'is_required', 'order', 
        'show_in_table', 'options_preview', 'has_validation'
    ]
    list_filter = [FieldTypeFilter, 'is_required', 'show_in_table', 'form']
    search_fields = ['label', 'form__title', 'placeholder']
    ordering = ['form', 'order', 'id']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('form', 'label', 'field_type', 'placeholder')
        }),
        ('Validation', {
            'fields': ('is_required', 'min_length', 'max_length')
        }),
        ('Options', {
            'fields': ('options', 'options_preview'),
            'description': 'Enter options as JSON array for select, radio, and checkbox fields'
        }),
        ('Display', {
            'fields': ('order', 'show_in_table')
        }),
    )
    
    readonly_fields = ['options_preview']
    
    inlines = [FormValidationInline]
    
    def options_preview(self, obj):
        if obj.options:
            try:
                options_list = obj.get_options_list()
                if options_list:
                    return format_html(
                        '<ul>{}</ul>',
                        ''.join([f'<li>{option}</li>' for option in options_list])
                    )
            except:
                return format_html('<span style="color: red;">Invalid JSON format</span>')
        return '-'
    options_preview.short_description = 'Options Preview'
    
    def has_validation(self, obj):
        return hasattr(obj, 'validation') and obj.validation is not None
    has_validation.boolean = True
    has_validation.short_description = 'Has Validation'
    
    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
       
        if 'options' in form.base_fields:
            form.base_fields['options'].help_text = (
                'Enter options as JSON array: ["Option 1", "Option 2", "Option 3"] '
                'or comma-separated values: Option 1, Option 2, Option 3'
            )
        return form


@admin.register(FormSubmission)
class FormSubmissionAdmin(admin.ModelAdmin):
    list_display = ['id', 'form', 'formatted_data_display', 'submitted_at']
    readonly_fields = ['formatted_data_display']

    def formatted_data_display(self, obj):
        html = ""
        for k, v in obj.submitted_data.items():
            if isinstance(v, dict):
                html += f"<b>{k}:</b><br>"
                for sub_k, sub_v in v.items():
                    html += f"&nbsp;&nbsp;&nbsp;&nbsp;<i>{sub_k}:</i> {sub_v}<br>"
            elif isinstance(v, str) and v.endswith(('.jpg', '.png', '.jpeg')):
                html += f"<b>{k}:</b><br><img src='{v}' height='100'/><br>"
            elif isinstance(v, str) and v.endswith(('.pdf', '.doc', '.docx')):
                html += f"<b>{k}:</b> <a href='{v}' target='_blank'>Download</a><br>"
            elif isinstance(v, list):
                html += f"<b>{k}:</b> {', '.join(str(i) for i in v)}<br>"
            else:
                html += f"<b>{k}:</b> {v}<br>"
        return format_html(html)

    formatted_data_display.short_description = "Submitted Data"

@admin.register(TableColumn)
class TableColumnAdmin(admin.ModelAdmin):
    list_display = ['form', 'field_label', 'column_name', 'order', 'is_visible']
    list_filter = ['form', 'is_visible']
    search_fields = ['form__title', 'field_label', 'column_name']
    ordering = ['form', 'order', 'id']
    
    fieldsets = (
        ('Column Information', {
            'fields': ('form', 'field_label', 'column_name')
        }),
        ('Display Settings', {
            'fields': ('order', 'is_visible')
        }),
    )


@admin.register(FormValidation)
class FormValidationAdmin(admin.ModelAdmin):
    list_display = [
        'field', 'field_form', 'min_value', 'max_value', 
        'regex_pattern', 'custom_error_message'
    ]
    list_filter = ['field__form', 'field__field_type']
    search_fields = ['field__label', 'field__form__title', 'custom_error_message']
    
    fieldsets = (
        ('Field Information', {
            'fields': ('field',)
        }),
        ('Numeric Validation', {
            'fields': ('min_value', 'max_value')
        }),
        ('Pattern Validation', {
            'fields': ('regex_pattern', 'custom_error_message')
        }),
    )
    
    def field_form(self, obj):
        return obj.field.form.title
    field_form.short_description = 'Form'
    field_form.admin_order_field = 'field__form__title'
    
    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        if 'regex_pattern' in form.base_fields:
            form.base_fields['regex_pattern'].help_text = (
                'Enter a regular expression pattern for validation. '
                'Example: ^[a-zA-Z0-9]+$ for alphanumeric only'
            )
        return form



admin.site.site_header = 'Dynamic Forms Administration'
admin.site.site_title = 'Dynamic Forms Admin'
admin.site.index_title = 'Welcome to Dynamic Forms Administration'

class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    verbose_name_plural = 'Profile'
    extra = 0
    fields = (
        'bio', 'avatar', 'mobile', 'dob', 'designation', 
        'address', 'staff_id', 'role', 'additional_permissions'
    )
    filter_horizontal = ['additional_permissions']
    readonly_fields = ['staff_id', 'created_at']

class CustomUserAdmin(BaseUserAdmin):
    inlines = (UserProfileInline,)
    list_display = (
        'username', 'email', 'first_name', 'last_name', 
        'get_role', 'get_additional_permissions_count', 
        'is_staff', 'is_active', 'date_joined'
    )
    list_filter = (
        'is_staff', 'is_active', 'is_superuser', 
        'userprofile__role', 'userprofile__designation'
    )
    search_fields = ('username', 'first_name', 'last_name', 'email')
    ordering = ('-date_joined',)
    
    def get_role(self, obj):
        try:
            profile = obj.userprofile
            if profile.role:
                return format_html(
                    '<span style="background-color: #e3f2fd; color: #1976d2; padding: 2px 8px; border-radius: 12px; font-size: 11px;">{}</span>',
                    profile.role.name
                )
            return format_html('<span style="color: #757575;">No Role</span>')
        except UserProfile.DoesNotExist:
            return format_html('<span style="color: #f44336;">No Profile</span>')
    get_role.short_description = 'Role'
    get_role.admin_order_field = 'userprofile__role__name'
    
    def get_additional_permissions_count(self, obj):
        try:
            profile = obj.userprofile
            count = profile.additional_permissions.count()
            if count > 0:
                return format_html(
                    '<span style="background-color: #fff3e0; color: #f57c00; padding: 2px 8px; border-radius: 12px; font-size: 11px;">+{} extra</span>',
                    count
                )
            return format_html('<span style="color: #757575;">None</span>')
        except UserProfile.DoesNotExist:
            return format_html('<span style="color: #f44336;">No Profile</span>')
    get_additional_permissions_count.short_description = 'Extra Permissions'

# UserProfile Admin
@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = [
        'get_user_info', 'get_role_info', 'designation', 
        'staff_id', 'mobile', 'get_total_permissions', 'created_at'
    ]
    list_filter = ['role', 'designation', 'created_at']
    search_fields = [
        'user__username', 'user__first_name', 'user__last_name', 
        'user__email', 'staff_id', 'mobile'
    ]
    readonly_fields = ['staff_id', 'created_at', 'get_user_permissions_summary']
    filter_horizontal = ['additional_permissions']
    
    fieldsets = (
        ('User Information', {
            'fields': ('user', 'staff_id', 'created_at')
        }),
        ('Personal Details', {
            'fields': ('bio', 'avatar', 'mobile', 'dob', 'designation', 'address'),
            'classes': ('collapse',)
        }),
        ('Role & Permissions', {
            'fields': ('role', 'additional_permissions', 'get_user_permissions_summary'),
            'description': 'Role permissions are inherited automatically. Additional permissions are extra.'
        })
    )
    
    def get_user_info(self, obj):
        return format_html(
            '<strong>{}</strong><br><small style="color: #757575;">{} ({})</small>',
            f"{obj.user.first_name} {obj.user.last_name}".strip() or obj.user.username,
            obj.user.email,
            obj.user.username
        )
    get_user_info.short_description = 'User Details'
    get_user_info.admin_order_field = 'user__first_name'
    
    def get_role_info(self, obj):
        if obj.role:
            role_perms_count = obj.role.permissions.count()
            return format_html(
                '<span style="background-color: #e8f5e8; color: #2e7d32; padding: 4px 8px; border-radius: 4px; font-weight: bold;">{}</span><br>'
                '<small style="color: #757575;">{} permissions</small>',
                obj.role.name,
                role_perms_count
            )
        return format_html('<span style="color: #757575; font-style: italic;">No Role Assigned</span>')
    get_role_info.short_description = 'Role Information'
    get_role_info.admin_order_field = 'role__name'
    
    def get_total_permissions(self, obj):
        role_count = obj.role.permissions.count() if obj.role else 0
        additional_count = obj.additional_permissions.count()
        total = role_count + additional_count
        
        if total > 0:
            return format_html(
                '<strong style="color: #1976d2;">{}</strong><br>'
                '<small style="color: #757575;">{} role + {} extra</small>',
                total, role_count, additional_count
            )
        return format_html('<span style="color: #757575;">0</span>')
    get_total_permissions.short_description = 'Total Permissions'
    
    def get_user_permissions_summary(self, obj):
        if not obj.pk:
            return "Save the user first to see permissions summary."
        
        role_permissions = list(obj.get_role_permissions().values_list('name', flat=True))
        additional_permissions = list(obj.get_additional_permissions().values_list('name', flat=True))
        
        html = []
        
        if role_permissions:
            html.append('<h4 style="color: #2e7d32; margin-bottom: 8px;">📋 Role Permissions ({})</h4>'.format(len(role_permissions)))
            html.append('<div style="background: #f1f8e9; padding: 10px; border-radius: 4px; margin-bottom: 15px;">')
            for perm in role_permissions[:10]:
                html.append(f'<span style="background: #c8e6c9; padding: 2px 6px; margin: 2px; border-radius: 3px; font-size: 11px;">{perm}</span>')
            if len(role_permissions) > 10:
                html.append(f'<br><small>... and {len(role_permissions) - 10} more</small>')
            html.append('</div>')
        
        if additional_permissions:
            html.append('<h4 style="color: #f57c00; margin-bottom: 8px;">➕ Additional Permissions ({})</h4>'.format(len(additional_permissions)))
            html.append('<div style="background: #fff8e1; padding: 10px; border-radius: 4px;">')
            for perm in additional_permissions[:10]: 
                html.append(f'<span style="background: #ffcc02; padding: 2px 6px; margin: 2px; border-radius: 3px; font-size: 11px;">{perm}</span>')
            if len(additional_permissions) > 10:
                html.append(f'<br><small>... and {len(additional_permissions) - 10} more</small>')
            html.append('</div>')
        
        if not role_permissions and not additional_permissions:
            html.append('<p style="color: #757575; font-style: italic;">No permissions assigned yet.</p>')
        
        return mark_safe(''.join(html))
    get_user_permissions_summary.short_description = 'Permissions Summary'

@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ['name', 'get_permissions_count', 'get_users_count', 'created_at']
    list_filter = ['created_at']
    search_fields = ['name', 'description']
    filter_horizontal = ['permissions']
    readonly_fields = ['created_at', 'get_permissions_summary', 'get_assigned_users']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'description', 'created_at')
        }),
        ('Permissions', {
            'fields': ('permissions', 'get_permissions_summary'),
            'description': 'Select permissions that will be automatically granted to users with this role.'
        }),
        ('Users with this Role', {
            'fields': ('get_assigned_users',),
            'classes': ('collapse',)
        })
    )
    
    def get_permissions_count(self, obj):
        count = obj.permissions.count()
        if count > 0:
            return format_html(
                '<span style="background-color: #e3f2fd; color: #1976d2; padding: 4px 8px; border-radius: 12px; font-weight: bold;">{}</span>',
                count
            )
        return format_html('<span style="color: #757575;">0</span>')
    get_permissions_count.short_description = 'Permissions'
    get_permissions_count.admin_order_field = 'permissions__count'
    
    def get_users_count(self, obj):
        count = obj.userprofile_set.count()
        if count > 0:
            return format_html(
                '<span style="background-color: #e8f5e8; color: #2e7d32; padding: 4px 8px; border-radius: 12px; font-weight: bold;">{}</span>',
                count
            )
        return format_html('<span style="color: #757575;">0</span>')
    get_users_count.short_description = 'Users'
    
    def get_permissions_summary(self, obj):
        if not obj.pk:
            return "Save the role first to see permissions summary."
        
        permissions = obj.permissions.all()
        if not permissions:
            return format_html('<p style="color: #757575; font-style: italic;">No permissions assigned to this role.</p>')
        
        apps = {}
        for perm in permissions:
            app_label = perm.content_type.app_label
            if app_label not in apps:
                apps[app_label] = []
            apps[app_label].append(perm.name)
        
        html = []
        for app, perms in apps.items():
            html.append(f'<h4 style="color: #1976d2; margin-bottom: 8px;">📱 {app.title()} ({len(perms)})</h4>')
            html.append('<div style="background: #f5f5f5; padding: 8px; border-radius: 4px; margin-bottom: 10px;">')
            for perm in perms:
                html.append(f'<span style="background: #e0e0e0; padding: 2px 6px; margin: 2px; border-radius: 3px; font-size: 11px;">{perm}</span>')
            html.append('</div>')
        
        return mark_safe(''.join(html))
    get_permissions_summary.short_description = 'Permissions by App'
    
    def get_assigned_users(self, obj):
        if not obj.pk:
            return "Save the role first to see assigned users."
        
        users = obj.userprofile_set.select_related('user')
        if not users:
            return format_html('<p style="color: #757575; font-style: italic;">No users assigned to this role.</p>')
        
        html = ['<div style="background: #f9f9f9; padding: 10px; border-radius: 4px;">']
        for profile in users:
            user = profile.user
            admin_url = reverse('admin:auth_user_change', args=[user.pk])
            html.append(
                f'<div style="margin: 5px 0; padding: 5px; background: white; border-radius: 3px;">'
                f'<a href="{admin_url}" style="text-decoration: none; color: #1976d2; font-weight: bold;">'
                f'{user.first_name} {user.last_name} ({user.username})</a>'
                f'<small style="color: #757575; display: block;">{user.email}</small>'
                f'</div>'
            )
        html.append('</div>')
        
        return mark_safe(''.join(html))
    get_assigned_users.short_description = 'Users with this Role'


# Enhanced Permission Admin (optional)
class PermissionAdmin(admin.ModelAdmin):
    list_display = ['name', 'content_type', 'codename', 'get_roles_using', 'get_users_using']
    list_filter = ['content_type__app_label', 'content_type']
    search_fields = ['name', 'codename']
    readonly_fields = ['content_type', 'codename']
    
    def get_roles_using(self, obj):
        roles = obj.role_set.all()
        count = roles.count()
        if count > 0:
            return format_html(
                '<span style="background-color: #e3f2fd; color: #1976d2; padding: 2px 8px; border-radius: 12px; font-size: 11px;">{} roles</span>',
                count
            )
        return format_html('<span style="color: #757575;">None</span>')
    get_roles_using.short_description = 'Used in Roles'
    
    def get_users_using(self, obj):
        users = obj.user_profiles_with_additional_perms.all()
        count = users.count()
        if count > 0:
            return format_html(
                '<span style="background-color: #e8f5e8; color: #2e7d32; padding: 2px 8px; border-radius: 12px; font-size: 11px;">{} users</span>',
                count
            )
        return format_html('<span style="color: #757575;">None</span>')
    get_users_using.short_description = 'Extra for Users'



admin.site.register(OrganizationHierarchy)

admin.site.register(HierarchyRole)

admin.site.register(Donor)



@admin.register(NewProject)
class NewProjectAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'project_owner', 'start_date', 'end_date', 'status')
    list_filter = ('status',)
    search_fields = ('name', 'summary', 'project_owner__username')


admin.site.register(Indicator)

admin.site.register(UserAssignment)

admin.site.register(State)

admin.site.register(District)

admin.site.register(Block)

admin.site.register(GramPanchayat)

admin.site.register(Village)

admin.site.register(Participant)

@admin.register(FormAssignment)
class FormAssignmentAdmin(admin.ModelAdmin):
    list_display = ['user', 'form', 'assigned_by', 'assigned_at', 'is_active']
    list_filter = ['is_active', 'assigned_at', 'form']
    search_fields = ['user__username', 'user__first_name', 'form__title']
    readonly_fields = ['assigned_at']

admin.site.site_header = "Phia Management System"
admin.site.site_title = "Piha Management Admin"
admin.site.index_title = "Welcome to Phia Management Administration"