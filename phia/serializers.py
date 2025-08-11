from rest_framework import serializers
from django.contrib.auth.models import User
from .models import *
from django.contrib.auth.models import Permission
from .models import (
    Community,UserProfile,Participant,DynamicForm,FormField,FormSubmission,TableColumn,
    FormValidation,PermissionLabel,Role, OrganizationHierarchy,HierarchyRole,Donor,
      NewProject,Indicator,State,District,Block,GramPanchayat,Village,UserAssignment
)

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'is_staff']


class CommunitySerializer(serializers.ModelSerializer):
    created_by = UserSerializer(read_only=True)

    class Meta:
        model = Community
        fields = ['id', 'name', 'description', 'created_at', 'created_by']

class PermissionSerializer(serializers.ModelSerializer):
    content_type_name = serializers.CharField(source='content_type.model', read_only=True)
    app_label = serializers.CharField(source='content_type.app_label', read_only=True)

    class Meta:
        model = Permission
        fields = ['id', 'name', 'codename', 'content_type_name', 'app_label']

class PermissionLabelSerializer(serializers.ModelSerializer):
    permission_id = serializers.IntegerField(source='permission.id')
    codename = serializers.CharField(source='permission.codename', read_only=True)
    app_label = serializers.CharField(source='permission.content_type.app_label', read_only=True)
    model = serializers.CharField(source='permission.content_type.model', read_only=True)
    name = serializers.CharField(source='permission.name', read_only=True)

    class Meta:
        model = PermissionLabel
        fields = ['id', 'permission_id', 'codename', 'app_label', 'model', 'name', 'custom_label']

class RoleSerializer(serializers.ModelSerializer):
    permissions = PermissionSerializer(many=True, read_only=True)
    permission_ids = serializers.ListField(
        child=serializers.IntegerField(),
        write_only=True,
        required=False
    )

    class Meta:
        model = Role
        fields = ['id', 'name', 'description', 'permissions', 'permission_ids', 'created_at']

    def create(self, validated_data):
        permission_ids = validated_data.pop('permission_ids', [])
        role = Role.objects.create(**validated_data)
        
        if permission_ids:
            permissions = Permission.objects.filter(id__in=permission_ids)
            role.permissions.set(permissions)
        
        return role

    def update(self, instance, validated_data):
        permission_ids = validated_data.pop('permission_ids', None)
        
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        
        if permission_ids is not None:
            permissions = Permission.objects.filter(id__in=permission_ids)
            instance.permissions.set(permissions)
        
        return instance

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name']

class UserProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    role_name = serializers.CharField(source='role.name', read_only=True)
    role_permissions = PermissionSerializer(source='role.permissions', many=True, read_only=True)
    additional_permissions = PermissionSerializer(many=True, read_only=True)

    class Meta:
        model = UserProfile
        fields = [
            'id', 'user', 'bio', 'avatar', 'mobile', 'dob', 'designation', 
            'address', 'staff_id', 'role', 'role_name', 'role_permissions',
            'additional_permissions', 'created_at'
        ]

class FullUserProfileCreateSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username')
    email = serializers.EmailField(source='user.email')
    first_name = serializers.CharField(source='user.first_name')
    last_name = serializers.CharField(source='user.last_name', required=False)
    password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True)
    role_id = serializers.IntegerField(required=False, allow_null=True)

    class Meta:
        model = UserProfile
        fields = [
            'username', 'email', 'first_name', 'last_name',
            'password', 'confirm_password', 'mobile', 'dob',
            'designation', 'address', 'role_id'
        ]

    def validate(self, data):
        if data['password'] != data['confirm_password']:
            raise serializers.ValidationError("Passwords do not match.")
        return data

    def create(self, validated_data):
        user_data = validated_data.pop('user')
        password = validated_data.pop('password')
        validated_data.pop('confirm_password')
        role_id = validated_data.pop('role_id', None)

        user = User.objects.create_user(
            username=user_data['username'],
            email=user_data['email'],
            first_name=user_data['first_name'],
            last_name=user_data.get('last_name', '')
        )
        user.set_password(password)
        user.is_staff = True
        user.save()

        role = None
        if role_id:
            try:
                role = Role.objects.get(id=role_id)
            except Role.DoesNotExist:
                pass

        profile = UserProfile.objects.create(user=user, role=role, **validated_data)
        return profile


class FormValidationSerializer(serializers.ModelSerializer):
    class Meta:
        model = FormValidation
        fields = ['min_value', 'max_value', 'regex_pattern', 'custom_error_message']
class TableColumnSerializer(serializers.ModelSerializer):
    class Meta:
        model = TableColumn
        fields = ['id', 'field_label', 'column_name', 'order', 'is_visible']

class ParticipantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Participant
        fields = ['id', 'name']

class FormFieldSerializer(serializers.ModelSerializer):
    options = serializers.SerializerMethodField()
    validation = FormValidationSerializer(read_only=True)
    
    class Meta:
        model = FormField
        fields = '__all__'
    
    def get_options(self, obj):
        return obj.get_options_list()

    def create(self, validated_data):
        options_data = self.context.get('options', [])
        validation_data = self.context.get('validation', {})
        
        form = validated_data.get('form') or self.context.get('form')
        field = FormField.objects.create(**validated_data)
        
        if options_data:
            field.set_options_list(options_data)
            field.save()
        
        if validation_data:
            FormValidation.objects.create(field=field, **validation_data)
        
        return field
    
    def update(self, instance, validated_data):
        options_data = self.context.get('options', [])
        validation_data = self.context.get('validation', {})
        
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        
        if options_data:
            instance.set_options_list(options_data)
        
        instance.save()
        
       
        if validation_data:
            validation, created = FormValidation.objects.get_or_create(
                field=instance,
                defaults=validation_data
            )
            if not created:
                for attr, value in validation_data.items():
                    setattr(validation, attr, value)
                validation.save()
        
        return instance
    def validate(self, data):
        for field in ['min_length', 'max_length']:
            if data.get(field) == '':
                data[field] = None
        return data
    def validate_min_length(self, value):
        if value == '':
            return None
        return value

    def validate_max_length(self, value):
        if value == '':
            return None
        
class FormFieldCreateSerializer(serializers.ModelSerializer):
    options = serializers.ListField(child=serializers.CharField(), required=False)
    validation = FormValidationSerializer(required=False)

    class Meta:
        model = FormField
        fields = [
            'id',  
            'label', 'field_type', 'placeholder', 'options', 'is_required',
            'min_length', 'max_length', 'order', 'show_in_table', 'validation'
        ]

    def create(self, validated_data):
        options_data = validated_data.pop('options', [])
        validation_data = validated_data.pop('validation', {})

        validated_data['min_length'] = int(validated_data.get('min_length')) if validated_data.get('min_length') not in [None, ''] else None
        validated_data['max_length'] = int(validated_data.get('max_length')) if validated_data.get('max_length') not in [None, ''] else None

        validated_data['min_length'] = int(validated_data.get('min_length')) if validated_data.get('min_length') not in [None, ''] else None
        validated_data['max_length'] = int(validated_data.get('max_length')) if validated_data.get('max_length') not in [None, ''] else None
        
        field = FormField.objects.create(**validated_data)
        if options_data:
            field.set_options_list(options_data)
            field.save()

        if validation_data:
            FormValidation.objects.create(field=field, **validation_data)

        return field

    def update(self, instance, validated_data):
        options_data = validated_data.pop('options', [])
        validation_data = validated_data.pop('validation', {})

        instance.label = validated_data.get('label', instance.label)
        instance.placeholder = validated_data.get('placeholder', instance.placeholder)
        instance.is_required = validated_data.get('is_required', instance.is_required)
        instance.field_type = validated_data.get('field_type', instance.field_type)
        instance.order = validated_data.get('order', instance.order)
        instance.show_in_table = validated_data.get('show_in_table', instance.show_in_table)

        instance.min_length = int(validated_data.get('min_length')) if validated_data.get('min_length') not in [None, ''] else None
        instance.max_length = int(validated_data.get('max_length')) if validated_data.get('max_length') not in [None, ''] else None

        instance.save()

        if options_data:
            instance.set_options_list(options_data)
            instance.save()

        if validation_data:
            FormValidation.objects.update_or_create(field=instance, defaults=validation_data)

        return instance




class DynamicFormSerializer(serializers.ModelSerializer):
    fields = FormFieldSerializer(many=True) 
    table_columns = TableColumnSerializer(many=True, read_only=True)
    submission_count = serializers.SerializerMethodField()
    participant = serializers.StringRelatedField()
    class Meta:
        model = DynamicForm
        fields = [
            'id', 'title', 'description','participant', 'fields', 'table_columns',
            'submission_count', 'created_at', 'updated_at', 'is_active',
        ]
        read_only_fields = ['created_at', 'updated_at']

    def get_submission_count(self, obj):
        return obj.submissions.count()

    def create(self, validated_data):
        fields_data = validated_data.pop('fields', [])
        form = DynamicForm.objects.create(**validated_data)

        for field in fields_data:
            min_length = field.get('min_length')
            max_length = field.get('max_length')
            field['min_length'] = None if min_length in [None, ''] else int(min_length)
            field['max_length'] = None if max_length in [None, ''] else int(max_length)
            FormField.objects.create(form=form, **field)

        return form

    def update(self, instance, validated_data):
        fields_data = validated_data.pop('fields', None)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        if fields_data is not None:
            instance.fields.all().delete()
            for field in fields_data:
                field['min_length'] = None if field.get('min_length') in [None, ''] else int(field['min_length'])
                field['max_length'] = None if field.get('max_length') in [None, ''] else int(field['max_length'])
                FormField.objects.create(form=instance, **field)

        return instance


class DynamicFormCreateSerializer(serializers.ModelSerializer):
    fields = serializers.ListField(child=serializers.DictField(), write_only=True, required=False)
    table_columns = serializers.ListField(child=serializers.DictField(), write_only=True, required=False)
    
    class Meta:
        model = DynamicForm
        fields = ['id', 'title', 'description','participant', 'fields', 'table_columns', 'is_active']
    
    def create(self, validated_data):
        fields_data = validated_data.pop('fields', [])
        table_columns_data = validated_data.pop('table_columns', [])
        
        form = DynamicForm.objects.create(**validated_data)
        
        for field_data in fields_data:
            options = field_data.pop('options', [])
            validation = field_data.pop('validation', {})
            field = FormField.objects.create(form=form, **field_data)
            
            if options:
                field.set_options_list(options)
                field.save()
            
            if validation:
                FormValidation.objects.create(field=field, **validation)
        
        for column_data in table_columns_data:
            TableColumn.objects.create(form=form, **column_data)
        
        return form
    
    def update(self, instance, validated_data):
        fields_data = validated_data.pop('fields', [])
        table_columns_data = validated_data.pop('table_columns', [])
        
        instance.title = validated_data.get('title', instance.title)
        instance.description = validated_data.get('description', instance.description)
        instance.is_active = validated_data.get('is_active', instance.is_active)
        instance.save()
        
        instance.fields.all().delete()
        for field_data in fields_data:
            options = field_data.pop('options', [])
            validation = field_data.pop('validation', {})
            
            field_data['form'] = instance  
            field = FormField.objects.create(**field_data)
            
            if options:
                field.set_options_list(options)
                field.save()
            
            if validation:
                FormValidation.objects.create(field=field, **validation)
        
        instance.table_columns.all().delete()
        for column_data in table_columns_data:
            TableColumn.objects.create(form=instance, **column_data)
        
        return instance


class FormSubmissionSerializer(serializers.ModelSerializer):
    form_title = serializers.CharField(source='form.title', read_only=True)
    submitted_data = serializers.JSONField()
    form = serializers.PrimaryKeyRelatedField(queryset=DynamicForm.objects.all(), write_only=True)
    ip_address = serializers.CharField(read_only=True)
    submitted_by_name = serializers.CharField(source='submitted_by.get_full_name', read_only=True)
   
    class Meta:
        model = FormSubmission
        fields = ['id','form', 'form_title', 'submitted_data', 'submitted_at', 'ip_address', 'submitted_by', 'submitted_by_name']
        read_only_fields = ['submitted_at', 'ip_address', 'form_title', 'submitted_by']
    
    def create(self, validated_data):
        request = self.context.get('request')
        if request:
            validated_data['ip_address'] = self.get_client_ip(request)
            if request.user.is_authenticated:
                validated_data['submitted_by'] = request.user
        return super().create(validated_data)
    
    def get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class FormSubmissionDetailSerializer(serializers.ModelSerializer):
    form_title = serializers.CharField(source='form.title', read_only=True)
    formatted_data = serializers.SerializerMethodField()
    ip_address = serializers.CharField(read_only=True)
    submitted_by_name = serializers.CharField(source='submitted_by.get_full_name', read_only=True)

    class Meta:
        model = FormSubmission
        fields = [
            'id',
            'form',           
            'form_title',     
            'submitted_data',
            'submitted_at',
            'ip_address',
            'submitted_by',
            'submitted_by_name',
            'formatted_data'
        ]  
        read_only_fields = ['submitted_at', 'ip_address', 'form_title', 'submitted_by']  
    
    def get_formatted_data(self, obj):
        formatted = {}
        form_fields = {field.label: field for field in obj.form.fields.all()}
        
        for key, value in obj.submitted_data.items():
            if key in form_fields:
                field = form_fields[key]
                if field.field_type in ['select', 'radio']:
                    formatted[key] = value
                elif field.field_type == 'multicheckbox':
                    formatted[key] = ', '.join(value) if isinstance(value, list) else value
                elif field.field_type == 'checkbox':
                    formatted[key] = 'Yes' if value else 'No'
                else:
                    formatted[key] = value
            else:
                formatted[key] = value
        
        return formatted

class FormSubmissionUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = FormSubmission
        fields = ['submitted_data']
    
        def update(self, instance, validated_data):
            instance.submitted_data = validated_data.get('submitted_data', instance.submitted_data)
            instance.save()
            return instance


        
class HierarchyRoleSerializer(serializers.ModelSerializer):
    role_name = serializers.CharField(source='role.name', read_only=True)
    
    class Meta:
        model = HierarchyRole
        fields = ['id', 'role', 'role_name', 'order']

class OrganizationHierarchySerializer(serializers.ModelSerializer):
    hierarchy_roles = HierarchyRoleSerializer(many=True, read_only=True)
    organization_level_display = serializers.CharField(source='get_organization_level_display', read_only=True)
    parent_field_display = serializers.CharField(source='get_parent_field_display', read_only=True)
    roles = serializers.ListField(write_only=True, child=serializers.DictField(), required=False)

    class Meta:
        model = OrganizationHierarchy
        fields = [
            'id', 'name', 'organization_level', 'organization_level_display',
            'parent_field', 'parent_field_display', 'order', 'status',
            'created_at', 'updated_at', 'hierarchy_roles', 'roles'
        ]
    def create(self, validated_data):
        roles_data = validated_data.pop('roles', [])
        hierarchy = OrganizationHierarchy.objects.create(**validated_data)

        created_role_ids = set()
        for index, role_data in enumerate(roles_data):
            role_id = role_data['id']
            if role_id in created_role_ids:
                continue  
            HierarchyRole.objects.create(
                hierarchy=hierarchy,
                role_id=role_id,
                order=index
            )
            created_role_ids.add(role_id)

        return hierarchy


class AdminUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'last_name', 'email', 'password', 'is_staff', 'is_superuser']
        extra_kwargs = {
            'password': {'write_only': True, 'required': False}
        }

    def create(self, validated_data):
        user = User.objects.create_user(**validated_data)
        user.is_staff = True
        user.is_superuser = True
        user.save()
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if password:
            instance.set_password(password)
        instance.save()
        return instance

class DonorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Donor
        fields = '__all__'
    def validate_name(self, value):
        if not value.strip():
            raise serializers.ValidationError("Donor name is required.")
        return value



class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = ['id', 'username', 'full_name', 'is_superuser']

    def get_full_name(self, obj):
      
        return f"{obj.first_name} {obj.last_name}".strip() or obj.username


class NewProjectSerializer(serializers.ModelSerializer):
    project_owner_name = serializers.SerializerMethodField()
    project_owner_username = serializers.CharField(source='project_owner.username', read_only=True)
    project_owner_is_superuser = serializers.BooleanField(source='project_owner.is_superuser', read_only=True)

    class Meta:
        model = NewProject
        fields = [
            'id', 'name', 'summary', 'project_owner',
            'project_owner_name', 'project_owner_username', 'project_owner_is_superuser',
            'start_date', 'end_date', 'status'
        ]

    def get_project_owner_name(self, obj):
        if obj.project_owner:
            return f"{obj.project_owner.first_name} {obj.project_owner.last_name}".strip() or obj.project_owner.username
        return None
    
class IndicatorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Indicator
        fields = '__all__'


class StateSerializer(serializers.ModelSerializer):
    class Meta:
        model = State
        fields = ['id', 'name', 'code']

class DistrictSerializer(serializers.ModelSerializer):
    state_name = serializers.CharField(source='state.name', read_only=True)
    
    class Meta:
        model = District
        fields = ['id', 'name', 'code', 'state', 'state_name']

class BlockSerializer(serializers.ModelSerializer):
    district_name = serializers.CharField(source='district.name', read_only=True)
    
    class Meta:
        model = Block
        fields = ['id', 'name', 'code', 'district', 'district_name']

class GramPanchayatSerializer(serializers.ModelSerializer):
    block_name = serializers.CharField(source='block.name', read_only=True)
    
    class Meta:
        model = GramPanchayat
        fields = ['id', 'name', 'code', 'block', 'block_name']

class VillageSerializer(serializers.ModelSerializer):
    gram_panchayat_name = serializers.CharField(source='gram_panchayat.name', read_only=True)
    
    class Meta:
        model = Village
        fields = ['id', 'name', 'code', 'gram_panchayat', 'gram_panchayat_name']


class UserAssignmentSerializer(serializers.ModelSerializer):
    indicator_name = serializers.CharField(source='indicator.name', read_only=True)
    user_username = serializers.CharField(source='user.username', read_only=True)
    user_full_name = serializers.SerializerMethodField()
    location_string = serializers.SerializerMethodField()
    state_name = serializers.CharField(source='state.name', read_only=True)
    district_name = serializers.CharField(source='district.name', read_only=True)
    block_name = serializers.CharField(source='block.name', read_only=True)
    gram_panchayat_name = serializers.CharField(source='gram_panchayat.name', read_only=True)
    village_name = serializers.CharField(source='village.name', read_only=True)
    
    class Meta:
        model = UserAssignment
        fields = [
            'id', 'indicator', 'indicator_name',
            'user', 'user_username', 'user_full_name',
            'organization_level', 'location_string',
            'state', 'state_name',
            'district', 'district_name',
            'block', 'block_name',
            'gram_panchayat', 'gram_panchayat_name',
            'village', 'village_name',
            'created_at'
        ]

    def get_user_full_name(self, obj):
        return f"{obj.user.first_name} {obj.user.last_name}".strip()

    def get_location_string(self, obj):
        return obj.get_location_string()

    def validate(self, data):
       
        organization_level = data.get('organization_level')
        state = data.get('state')
        district = data.get('district')
        block = data.get('block')
        gram_panchayat = data.get('gram_panchayat')
        village = data.get('village')

        if organization_level == 'state' and not state:
            raise serializers.ValidationError("State must be selected for state level organization")
        elif organization_level == 'district':
            if not state or not district:
                raise serializers.ValidationError("State and District must be selected for district level organization")
            if district and district.state != state:
                raise serializers.ValidationError("Selected district does not belong to the selected state")
        elif organization_level == 'block':
            if not state or not district or not block:
                raise serializers.ValidationError("State, District and Block must be selected for block level organization")
            if block and block.district != district:
                raise serializers.ValidationError("Selected block does not belong to the selected district")
        elif organization_level == 'gram_panchayat':
            if not state or not district or not block or not gram_panchayat:
                raise serializers.ValidationError("State, District, Block and Gram Panchayat must be selected for gram panchayat level organization")
            if gram_panchayat and gram_panchayat.block != block:
                raise serializers.ValidationError("Selected gram panchayat does not belong to the selected block")
        elif organization_level == 'village':
            if not state or not district or not block or not gram_panchayat or not village:
                raise serializers.ValidationError("All location fields must be selected for village level organization")
            if village and village.gram_panchayat != gram_panchayat:
                raise serializers.ValidationError("Selected village does not belong to the selected gram panchayat")

        return data


class FormAssignmentSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)
    username = serializers.CharField(source='user.username', read_only=True)
    form_title = serializers.CharField(source='form.title', read_only=True)
    assigned_by_name = serializers.CharField(source='assigned_by.get_full_name', read_only=True)
    
    class Meta:
        model = FormAssignment
        fields = ['id', 'user', 'form', 'user_name', 'username', 'form_title', 
                 'assigned_by', 'assigned_by_name', 'assigned_at', 'is_active']
        read_only_fields = ['assigned_at', 'assigned_by']

class UserFormListSerializer(serializers.ModelSerializer):
    assigned_forms = serializers.SerializerMethodField()
    user_id = serializers.IntegerField(source='id', read_only=True)  
    designation = serializers.SerializerMethodField()
    mobile = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = ['id', 'user_id', 'username', 'first_name', 'last_name', 'email', 'staff_id', 'designation', 'mobile', 'assigned_forms']
    
    def get_assigned_forms(self, obj):
        assignments = FormAssignment.objects.filter(user=obj, is_active=True)
        return [{'form_id': assignment.form.id, 'form_title': assignment.form.title} 
                for assignment in assignments]
    
    def get_staff_id(self, obj):
        try:
            return obj.userprofile.staff_id
        except:
            return None
    
    def get_designation(self, obj):
        try:
            return obj.userprofile.designation
        except:
            return None
    
    def get_mobile(self, obj):
        try:
            return obj.userprofile.mobile
        except:
            return None

class UserLoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField()

class AssignFormsSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    form_ids = serializers.ListField(child=serializers.IntegerField())
    notes = serializers.CharField(required=False, default="", allow_blank=True)   