from django.db import models
from django.contrib.auth.models import User
import uuid
from django.core.exceptions import ValidationError
import json
from django.contrib.contenttypes.models import ContentType
from django.contrib.auth.models import Permission
from django.utils.html import format_html

DESIGNATION_CHOICES = [
    ('react_developer', 'React Developer'),
    ('python_developer', 'Python Developer'),
    ('java_developer', 'Java Developer'),
    ('full_stack_developer', 'Full Stack Developer'),
    ('devops_engineer', 'DevOps Engineer'),
    ('data_scientist', 'Data Scientist'),
    ('machine_learning_engineer', 'Machine Learning Engineer'),
    ('backend_developer', 'Backend Developer'),
    ('frontend_developer', 'Frontend Developer'),
    ('mobile_app_developer', 'Mobile App Developer'),
    ('cloud_architect', 'Cloud Architect'),
    ('software_engineer', 'Software Engineer'),
    ('qa_engineer', 'Quality Assurance Engineer'),
    ('ui_ux_designer', 'UI/UX Designer'),
    ('database_administrator', 'Database Administrator'),
]
class Community(models.Model):
    name = models.CharField(max_length=200)
    description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)

    def __str__(self):
        return self.name

class PermissionLabel(models.Model):
    permission = models.OneToOneField(Permission, on_delete=models.CASCADE)
    custom_label = models.CharField(max_length=255, unique=True)

    def __str__(self):
        return f"{self.custom_label} ({self.permission.codename})"

class Role(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    permissions = models.ManyToManyField(Permission, blank=True)

    def __str__(self):
        return self.name

    def get_permissions(self):
        return self.permissions.all()

class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    bio = models.TextField(blank=True)
    avatar = models.ImageField(upload_to='avatars/', blank=True)
    mobile = models.CharField(max_length=15, blank=True)
    dob = models.DateField(null=True, blank=True)
    designation = models.CharField(max_length=100, blank=True, choices=DESIGNATION_CHOICES)
    address = models.TextField(blank=True)
    staff_id = models.CharField(max_length=50, unique=True, blank=True)
    role = models.ForeignKey(Role, on_delete=models.SET_NULL, null=True, blank=True)
    additional_permissions = models.ManyToManyField(
        Permission, 
        blank=True, 
        related_name='user_profiles_with_additional_perms'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.staff_id:
            self.staff_id = f"PHIA-{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.username}'s profile"

    def get_all_permissions(self):
        role_permissions = set()
        if self.role:
            role_permissions = set(self.role.get_permissions())
        
        additional_permissions = set(self.additional_permissions.all())
        
        return role_permissions.union(additional_permissions)

    def get_role_permissions(self):
        if self.role:
            return self.role.get_permissions()
        return Permission.objects.none()

    def get_additional_permissions(self):
        return self.additional_permissions.all()



class Participant(models.Model):
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name


class DynamicForm(models.Model):
    title = models.CharField(max_length=200, )
    description = models.TextField(blank=True)
    participant = models.ForeignKey(
    Participant,
    on_delete=models.CASCADE,
    default=1
)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return self.title

class FormField(models.Model):
    FIELD_TYPES = [
        ('text', 'Text'),
        ('number', 'Number'),
        ('email', 'Email'),
        ('textarea', 'Textarea'),
        ('select', 'Select'),
        ('radio', 'Radio'),
        ('checkbox', 'Checkbox'),
        ('multicheckbox', 'Multi Checkbox'),
        ('date', 'Date'),
        ('datetime', 'DateTime'),
        ('file', 'File'),
        ('password', 'Password'),
        ('tel', 'Telephone'),
        ('url', 'URL'),
        ('hidden', 'Hidden'),
        ('range', 'Range'),
        ('time', 'Time'),
        ('color', 'Color'),
        ('search', 'Search'),
        ('image', 'Image'),
    ]
    
    form = models.ForeignKey(DynamicForm, related_name='fields', on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    label = models.CharField(max_length=100)
    field_type = models.CharField(max_length=20, choices=FIELD_TYPES)
    placeholder = models.CharField(max_length=200, blank=True)
    options = models.TextField(blank=True) 
    is_required = models.BooleanField(default=False)
    min_length = models.PositiveIntegerField(null=True, blank=True,)
    max_length = models.PositiveIntegerField(null=True, blank=True)
    order = models.PositiveIntegerField(default=0)
    show_in_table = models.BooleanField(default=True)
    
    class Meta:
        unique_together = ('form', 'label')
        ordering = ['order', 'id']
    
    def clean(self):
        if self.field_type in ['select', 'radio', 'multicheckbox'] and not self.options:
            raise ValidationError('Options are required for select, radio, and multicheckbox fields.')
        
        if self.min_length and self.max_length and self.min_length > self.max_length:
            raise ValidationError('Minimum length cannot be greater than maximum length.')
    
    def get_options_list(self):
        if self.options:
            try:
                return json.loads(self.options)
            except json.JSONDecodeError:
             
                return [opt.strip() for opt in self.options.split(',') if opt.strip()]
        return []
    
    def set_options_list(self, options_list):
        self.options = json.dumps(options_list)
    
    def __str__(self):
        return f"{self.form.title} - {self.label}"

class FormSubmission(models.Model):
    form = models.ForeignKey(DynamicForm, related_name='submissions', on_delete=models.CASCADE)
    submitted_data = models.JSONField()
    submitted_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    uploaded_file = models.FileField(upload_to='uploads/', null=True, blank=True)
    submitted_by = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    
    class Meta:
        ordering = ['-submitted_at']
    
    def formatted_data_display(self):
        if not self.submitted_data:
            return "-"

        lines = []
        for key, value in self.submitted_data.items():
            if isinstance(value, str) and value.startswith("/media/"):
                lines.append(f"<strong>{key}:</strong> <a href='{value}' target='_blank'>View File</a>")
            elif isinstance(value, dict) and 'date' in value and 'time' in value:
                lines.append(f"<strong>{key}:</strong> {value['date']} {value['time']}")
            else:
                lines.append(f"<strong>{key}:</strong> {value}")
        return format_html("<br>".join(lines))

    formatted_data_display.short_description = "Submitted Data"
    
    def __str__(self):
        return f"{self.form.title} - {self.submitted_at}"

class TableColumn(models.Model):
    form = models.ForeignKey(DynamicForm, related_name='table_columns', on_delete=models.CASCADE)
    field_label = models.CharField(max_length=100)
    column_name = models.CharField(max_length=100)
    order = models.PositiveIntegerField(default=0)
    is_visible = models.BooleanField(default=True)
    
    class Meta:
        unique_together = ('form', 'field_label')
        ordering = ['order', 'id']
    
    def __str__(self):
        return f"{self.form.title} - {self.column_name}"

class FormValidation(models.Model):
    field = models.OneToOneField(FormField, related_name='validation', on_delete=models.CASCADE)
    min_value = models.FloatField(null=True, blank=True)
    max_value = models.FloatField(null=True, blank=True)
    regex_pattern = models.CharField(max_length=500, blank=True)
    custom_error_message = models.CharField(max_length=200, blank=True)
    
    def __str__(self):
        return f"Validation for {self.field.label}"
        

class OrganizationHierarchy(models.Model):
    ORGANIZATION_LEVEL_CHOICES = [
        ('state', 'State'),
        ('district', 'District'),
        ('gram_panchayat', 'Gram Panchayat/Town/City'),
        ('block', 'Block'),
        ('village', 'Village/Municipal Ward'),
    ]
    
    PARENT_LEVEL_CHOICES = [
        ('state_org', 'State Org'),
        ('district_level', 'District Level'),
        ('block_level', 'Block Level'),
        ('village_level', 'Village Level'),
        ('gram_panchayat_org', 'Gram Panchayat Org'),
    ]
    
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('inactive', 'Inactive'),
    ]
    
    name = models.CharField(max_length=200)
    organization_level = models.CharField(max_length=20, choices=ORGANIZATION_LEVEL_CHOICES)
    parent_field = models.CharField(max_length=20, choices=PARENT_LEVEL_CHOICES)
    order = models.IntegerField(default=0)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='active')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['order', 'name']
    
    def __str__(self):
        return self.name

class HierarchyRole(models.Model):
    hierarchy = models.ForeignKey(OrganizationHierarchy, on_delete=models.CASCADE, related_name='hierarchy_roles')
    role = models.ForeignKey('Role', on_delete=models.CASCADE)
    order = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['hierarchy', 'role']
        ordering = ['order']
    
    def __str__(self):
        return f"{self.hierarchy.name} - {self.role.name}"
    
class Donor(models.Model):
    name = models.CharField(max_length=255)
    contact_person_name = models.CharField(max_length=255, blank=True, null=True)
    contact_person_email = models.EmailField(blank=True, null=True)
    contact_person_mobile = models.CharField(max_length=15, blank=True, null=True)

    def __str__(self):
        return self.name
    

class NewProject(models.Model):
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('inactive', 'Inactive'),
    ]

    name = models.CharField(max_length=255)
    summary = models.TextField(blank=True)
    project_owner = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='owned_projects')
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='active')

    def __str__(self):
        return self.name



class Indicator(models.Model):
    ACTIVITY_CHOICES = [
        ("individual", "Individual"),
        ("activity_meeting", "Activity Meeting"),
        ("artisan_attended_training", "Artisan Attended Training"),
        ("assets", "Assets"),
        ("forest_activity", "Forest Activity"),
        ("group_activity_1", "Group Activity 1"),
        ("household_activity", "Household Activity"),
        ("individual_activity_1", "Individual Activity 1"),
        ("activity_indivial", "Activity indivial"),
        ("artisan_skill_training", "Artisan Skill Training"),
        ("cfr_data", "CFR Data"),
        ("groups", "Groups"),
        ("households", "Households"),
        ("households_testing", "Households Testing"),
        ("meeting_with_artisans", "Meeting with Artisans"),
        ("sidbi_households", "SIDBI Households"),
        ("home_made", "home made"),
        ]

    project = models.ForeignKey(NewProject, on_delete=models.CASCADE, related_name='indicators')
    s_no = models.PositiveIntegerField() 
    name = models.CharField(max_length=255)
    start_date = models.DateField()
    end_date = models.DateField()
    activity_type = models.CharField(max_length=50, choices=ACTIVITY_CHOICES)

    def __str__(self):
        return f"{self.project} - {self.s_no} - {self.name}"

    class Meta:
        unique_together = ('project', 's_no')  



class State(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=10, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['name']
    
    def __str__(self):
        return self.name

class District(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=10)
    state = models.ForeignKey(State, on_delete=models.CASCADE, related_name='districts')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['name']
        unique_together = ('code', 'state')
    
    def __str__(self):
        return f"{self.name}, {self.state.name}"

class Block(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=10)
    district = models.ForeignKey(District, on_delete=models.CASCADE, related_name='blocks')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['name']
        unique_together = ('code', 'district')
    
    def __str__(self):
        return f"{self.name}, {self.district.name}"

class GramPanchayat(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=10)
    block = models.ForeignKey(Block, on_delete=models.CASCADE, related_name='gram_panchayats')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['name']
        unique_together = ('code', 'block')
    
    def __str__(self):
        return f"{self.name}, {self.block.name}"

class Village(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=10)
    gram_panchayat = models.ForeignKey(GramPanchayat, on_delete=models.CASCADE, related_name='villages')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['name']
        unique_together = ('code', 'gram_panchayat')
    
    def __str__(self):
        return f"{self.name}, {self.gram_panchayat.name}"


class UserAssignment(models.Model):
    ORGANIZATION_LEVELS = [
        ('state', 'State'),
        ('district', 'District'),
        ('block', 'Block'),
        ('gram_panchayat', 'Gram Panchayat'),
        ('village', 'Village'),
    ]
    
    indicator = models.ForeignKey(Indicator, on_delete=models.CASCADE, related_name='assignments')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    organization_level = models.CharField(max_length=20, choices=ORGANIZATION_LEVELS)
    

    state = models.ForeignKey(State, on_delete=models.CASCADE, null=True, blank=True)
    district = models.ForeignKey(District, on_delete=models.CASCADE, null=True, blank=True)
    block = models.ForeignKey(Block, on_delete=models.CASCADE, null=True, blank=True)
    gram_panchayat = models.ForeignKey(GramPanchayat, on_delete=models.CASCADE, null=True, blank=True)
    village = models.ForeignKey(Village, on_delete=models.CASCADE, null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('indicator', 'user', 'organization_level', 'state', 'district', 'block', 'gram_panchayat', 'village')

    def clean(self):
        if self.organization_level == 'state' and not self.state:
            raise ValidationError("State must be selected for state level organization")
        elif self.organization_level == 'district' and (not self.state or not self.district):
            raise ValidationError("State and District must be selected for district level organization")
        elif self.organization_level == 'block' and (not self.state or not self.district or not self.block):
            raise ValidationError("State, District and Block must be selected for block level organization")
        elif self.organization_level == 'gram_panchayat' and (not self.state or not self.district or not self.block or not self.gram_panchayat):
            raise ValidationError("State, District, Block and Gram Panchayat must be selected for gram panchayat level organization")
        elif self.organization_level == 'village' and (not self.state or not self.district or not self.block or not self.gram_panchayat or not self.village):
            raise ValidationError("All location fields must be selected for village level organization")

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        location_str = self.get_location_string()
        return f"{self.indicator.name} → {self.user.username} ({self.organization_level}: {location_str})"

    def get_location_string(self):
        if self.organization_level == 'state':
            return self.state.name if self.state else 'N/A'
        elif self.organization_level == 'district':
            return f"{self.district.name}, {self.state.name}" if self.district and self.state else 'N/A'
        elif self.organization_level == 'block':
            return f"{self.block.name}, {self.district.name}" if self.block and self.district else 'N/A'
        elif self.organization_level == 'gram_panchayat':
            return f"{self.gram_panchayat.name}, {self.block.name}" if self.gram_panchayat and self.block else 'N/A'
        elif self.organization_level == 'village':
            return f"{self.village.name}, {self.gram_panchayat.name}" if self.village and self.gram_panchayat else 'N/A'
        return 'N/A'
    
class FormAssignment(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='form_assignments')
    form = models.ForeignKey(DynamicForm, on_delete=models.CASCADE, related_name='user_assignments')
    assigned_at = models.DateTimeField(auto_now_add=True)
    assigned_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='assignments_made')
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True, null=True)
    class Meta:
        unique_together = ('user', 'form')
        ordering = ['-assigned_at']
    
    def __str__(self):
        return f"{self.user.username} - {self.form.title}"