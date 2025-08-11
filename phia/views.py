from rest_framework.decorators import api_view, permission_classes, parser_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.authtoken.models import Token
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from .models import *
from .serializers import *
import csv
import io
import traceback
import os
from django.contrib.auth import get_user_model
from django.conf import settings
from django.db import transaction
from .models import DESIGNATION_CHOICES
from django.contrib.auth.models import Permission
from django.shortcuts import get_object_or_404
from django.db.models import Q, Count
from collections import defaultdict
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import MultiPartParser
from django.core.files.storage import default_storage
from django.contrib.auth.models import Permission
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters
from rest_framework import generics, status
from django.core.paginator import Paginator
from rest_framework.serializers import ModelSerializer
from rest_framework.authentication import TokenAuthentication
from rest_framework.views import APIView
import json
import io
import xlsxwriter
from django.http import HttpResponse
from rest_framework.decorators import api_view
from .models import (
    Community,UserProfile,Participant,DynamicForm,FormField,FormSubmission,TableColumn,
    FormValidation,PermissionLabel,Role, OrganizationHierarchy,HierarchyRole,Donor,
      NewProject,Indicator,State,District,Block,GramPanchayat,Village,UserAssignment
)
from .serializers import (
    CommunitySerializer, UserProfileSerializer,ParticipantSerializer,DynamicFormSerializer,FormFieldSerializer,
    FormSubmissionSerializer,TableColumnSerializer,FormValidationSerializer,PermissionLabelSerializer,RoleSerializer,
    OrganizationHierarchySerializer,HierarchyRoleSerializer,DonorSerializer,NewProjectSerializer,
    IndicatorSerializer,StateSerializer,BlockSerializer,GramPanchayatSerializer,VillageSerializer,UserAssignmentSerializer
)
from functools import wraps
from django.http import JsonResponse
import logging

logger = logging.getLogger(__name__)
User = get_user_model()
def handle_api_errors(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            logger.error(f"API Error in {func.__name__}: {str(e)}", exc_info=True)
            return Response(
                {'error': 'Internal server error', 'detail': str(e)}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    return wrapper
@api_view(['POST'])
@permission_classes([AllowAny])
def admin_login(request):
    username = request.data.get('username')
    password = request.data.get('password')
    
    if not username or not password:
        return Response({
            'error': 'Username and password are required'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    user = authenticate(username=username, password=password)
    
    if user and user.is_staff:
        token, created = Token.objects.get_or_create(user=user)
        return Response({
            'token': token.key,
            'user': UserSerializer(user).data,
            'message': 'Login successful'
        })
    else:
        return Response({
            'error': 'Invalid credentials or not an admin user'
        }, status=status.HTTP_401_UNAUTHORIZED)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def admin_logout(request):
    try:
        request.user.auth_token.delete()
        return Response({'message': 'Logged out successfully'})
    except:
        return Response({'error': 'Error logging out'}, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def admin_profile(request):
    if not request.user.is_staff:
        return Response({'error': 'Admin access required'}, status=status.HTTP_403_FORBIDDEN)
    
    return Response({
        'user': UserSerializer(request.user).data
    })

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def dashboard_stats(request):
    if not request.user.is_staff:
        return Response({'error': 'Admin access required'}, status=status.HTTP_403_FORBIDDEN)
    
    stats = {
        'total_users': User.objects.count(),
        'total_communities': Community.objects.count(),
        'total_admins': User.objects.filter(is_staff=True).count(),
        'recent_communities': CommunitySerializer(
            Community.objects.order_by('-created_at')[:5], many=True
        ).data
    }
    
    return Response(stats)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def communities_list(request):
    if not request.user.is_staff:
        return Response({'error': 'Admin access required'}, status=status.HTTP_403_FORBIDDEN)
    
    communities = Community.objects.all().order_by('-created_at')
    serializer = CommunitySerializer(communities, many=True)
    return Response(serializer.data)

class StandardResultsSetPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def all_permissions_list(request):
    permissions = Permission.objects.all().order_by(
        'content_type__app_label', 'content_type__model', 'codename'
    )

    data = [
        {
            'id': p.id,
            'name': p.name,
            'codename': p.codename,
            'content_type': str(p.content_type),
            'app_label': p.content_type.app_label,
            'model': p.content_type.model,
        }
        for p in permissions
    ]
    return Response(data)

@api_view(['GET', 'PUT'])
@permission_classes([IsAuthenticated])
def permission_label_list(request):
    if request.method == 'GET':
        permissions = Permission.objects.all().order_by('content_type__app_label', 'codename')
        response = []

        for perm in permissions:
            label_obj, _ = PermissionLabel.objects.get_or_create(permission=perm)
            serializer = PermissionLabelSerializer(label_obj)
            response.append(serializer.data)

        return Response(response)

    elif request.method == 'PUT':
        for item in request.data:
            try:
                perm = Permission.objects.get(id=item['permission_id'])
                label_obj, _ = PermissionLabel.objects.get_or_create(permission=perm)
                label_obj.custom_label = item['custom_label']
                label_obj.save()
            except Exception as e:
                continue
        return Response({'message': 'Labels updated'})

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def available_roles(request):
    roles = Role.objects.all()
    role_data = [
        {
            'id': role.id, 
            'name': role.name,
            'description': role.description,
            'permission_count': role.permissions.count()
        } 
        for role in roles
    ]
    return Response(role_data)

@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def role_list_create(request):
    if request.method == 'GET':
        roles = Role.objects.all().prefetch_related('permissions')
        serializer = RoleSerializer(roles, many=True)
        return Response(serializer.data)
    
    elif request.method == 'POST':
        serializer = RoleSerializer(data=request.data)
        if serializer.is_valid():
            role = serializer.save()
            return Response(RoleSerializer(role).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET', 'PUT', 'DELETE'])
@permission_classes([IsAuthenticated])
def role_detail_update_delete(request, pk):
    try:
        role = Role.objects.prefetch_related('permissions').get(pk=pk)
    except Role.DoesNotExist:
        return Response({'error': 'Role not found'}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        return Response(RoleSerializer(role).data)

    elif request.method == 'PUT':
        serializer = RoleSerializer(role, data=request.data)
        if serializer.is_valid():
            role = serializer.save()
            return Response(RoleSerializer(role).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'DELETE':
        role.delete()
        return Response({'message': 'Role deleted successfully'}, status=status.HTTP_204_NO_CONTENT)

@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def user_list_create(request):
    if not request.user.is_staff:
        return Response({'error': 'Admin access required'}, status=403)

    if request.method == 'GET':
        queryset = UserProfile.objects.select_related('user', 'role').prefetch_related(
            'role__permissions', 'additional_permissions'
        )

        name = request.GET.get('name')
        role = request.GET.get('role')
        mobile = request.GET.get('mobile')

        if name:
            queryset = queryset.filter(user__first_name__icontains=name)
        if role:
            queryset = queryset.filter(role__name__icontains=role)
        if mobile:
            queryset = queryset.filter(mobile__icontains=mobile)

        if not queryset.exists():
            return Response([])

        data = []
        for profile in queryset:
            role_permissions = list(profile.get_role_permissions().values(
                'id', 'name', 'codename', 'content_type__app_label', 'content_type__model'
            ))
            additional_permissions = list(profile.get_additional_permissions().values(
                'id', 'name', 'codename', 'content_type__app_label', 'content_type__model'
            ))
            
            data.append({
                'id': profile.id,
                'user_id': profile.user.id,
                'username': profile.user.username,
                'first_name': profile.user.first_name,
                'last_name': profile.user.last_name,
                'email': profile.user.email,
                'mobile': profile.mobile,
                'role': profile.role.name if profile.role else None,
                'role_id': profile.role.id if profile.role else None,
                'staff_id': profile.staff_id,
                'designation': profile.designation,
                'role_permissions': role_permissions,
                'additional_permissions': additional_permissions,
                'total_permissions_count': len(role_permissions) + len(additional_permissions)
            })
        
        return Response(data)

    elif request.method == 'POST':
        try:
            serializer = FullUserProfileCreateSerializer(data=request.data)
            if serializer.is_valid():
                profile = serializer.save()
                user = profile.user
                return Response({
                    'id': profile.id,
                    'username': user.username,
                    'first_name': user.first_name,
                    'last_name': user.last_name,
                    'email': user.email,
                    'mobile': profile.mobile,
                    'role': profile.role.name if profile.role else None,
                    'role_id': profile.role.id if profile.role else None,
                    'staff_id': profile.staff_id,
                }, status=201)
            return Response(serializer.errors, status=400)
        except Exception as e:
            traceback.print_exc()
            return Response({"error": str(e)}, status=500)

@api_view(['GET', 'PUT', 'DELETE'])
@permission_classes([IsAuthenticated])
def user_detail_update(request, pk):
    try:
        profile = UserProfile.objects.select_related('user', 'role').prefetch_related(
            'role__permissions', 'additional_permissions'
        ).get(pk=pk)
    except UserProfile.DoesNotExist:
        return Response({'error': 'User not found'}, status=404)

    if request.method == 'GET':
        role_permissions = list(profile.get_role_permissions().values(
            'id', 'name', 'codename', 'content_type__app_label', 'content_type__model'
        ))
        additional_permissions = list(profile.get_additional_permissions().values(
            'id', 'name', 'codename', 'content_type__app_label', 'content_type__model'
        ))
        
        return Response({
            'id': profile.id,
            'username': profile.user.username,
            'first_name': profile.user.first_name,
            'last_name': profile.user.last_name,
            'email': profile.user.email,
            'mobile': profile.mobile,
            'dob': profile.dob,
            'designation': profile.designation,
            'address': profile.address,
            'role': profile.role.name if profile.role else None,
            'role_id': profile.role.id if profile.role else None,
            'staff_id': profile.staff_id,
            'role_permissions': role_permissions,
            'additional_permissions': additional_permissions,
        })

    elif request.method == 'PUT':
        user = profile.user
        user.username = request.data.get('username', user.username)
        user.first_name = request.data.get('first_name', user.first_name)
        user.last_name = request.data.get('last_name', user.last_name)
        user.email = request.data.get('email', user.email)
        user.save()

        profile.mobile = request.data.get('mobile', profile.mobile)
        profile.dob = request.data.get('date_of_birth', profile.dob)
        profile.designation = request.data.get('designation', profile.designation)
        profile.address = request.data.get('address', profile.address)
        
        role_id = request.data.get('role_id')
        if role_id:
            try:
                role = Role.objects.get(id=role_id)
                profile.role = role
            except Role.DoesNotExist:
                return Response({'error': 'Role not found'}, status=400)
        elif role_id is None: 
            profile.role = None
            
        profile.save()

        return Response({'message': 'User updated successfully'})

    elif request.method == 'DELETE':
        profile.user.delete()
        return Response({'message': 'User deleted'})
    
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def designation_choices(request):
    if not request.user.is_staff:
        return Response({'error': 'Admin access required'}, status=403)

    choices = [{'value': value, 'label': label} for value, label in DESIGNATION_CHOICES]
    return Response(choices)

@api_view(['GET', 'POST', 'PUT'])
@permission_classes([IsAuthenticated])
def user_permissions(request, user_id):
    try:
        profile = UserProfile.objects.select_related('user', 'role').prefetch_related(
            'role__permissions', 'additional_permissions'
        ).get(user_id=user_id)
    except UserProfile.DoesNotExist:
        return Response({"error": "User not found"}, status=404)

    if request.method == 'GET':
        role_permissions = []
        additional_permissions = []

        if profile.role:
            role_perms = profile.get_role_permissions()
            role_permissions = [
                {
                    "id": perm.id,
                    "name": perm.name,
                    "codename": perm.codename,
                    "source": "role",
                    "role_name": profile.role.name
                }
                for perm in role_perms
            ]
      
        additional_perms = profile.get_additional_permissions()
        additional_permissions = [
            {
                "id": perm.id,
                "name": perm.name,
                "codename": perm.codename,
                "source": "additional"
            }
            for perm in additional_perms
        ]

        return Response({
            "role_permissions": role_permissions,
            "additional_permissions": additional_permissions,
            "all_permissions": role_permissions + additional_permissions
        })

    elif request.method == 'POST':
     
        permission_ids = request.data.get('permissions', [])

        try:
            permission_objs = Permission.objects.filter(id__in=permission_ids)
            profile.additional_permissions.set(permission_objs)
            return Response({"status": "Additional permissions updated"})
        except (ValueError, TypeError):
            return Response({"error": "Invalid permission IDs"}, status=400)

    elif request.method == 'PUT':
        permission_ids = request.data.get('additional_permissions', [])

        try:
            permission_objs = Permission.objects.filter(id__in=permission_ids)
            profile.additional_permissions.set(permission_objs)
            return Response({"status": "Additional permissions updated"})
        except (ValueError, TypeError):
            return Response({"error": "Invalid permission IDs"}, status=400)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def user_all_permissions(request, user_id):
    try:
        profile = UserProfile.objects.select_related('user', 'role').prefetch_related(
            'role__permissions', 'additional_permissions'
        ).get(user_id=user_id)
    except UserProfile.DoesNotExist:
        return Response({"error": "User not found"}, status=404)

    all_permissions = profile.get_all_permissions()
    
    result = [
        {
            "id": perm.id,
            "name": perm.name,
            "codename": perm.codename,
            "content_type": str(perm.content_type),
            "app_label": perm.content_type.app_label,
            "model": perm.content_type.model,
        }
        for perm in all_permissions
    ]

    return Response(result)



class CustomPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 100


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def participant_list(request):
    participants = Participant.objects.all()
    serializer = ParticipantSerializer(participants, many=True)
    return Response(serializer.data)


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def dynamic_form_list_create(request):
    
    if request.method == 'GET':
        forms = DynamicForm.objects.all()
        
        search = request.GET.get('search', '')
        if search:
            forms = forms.filter(
                Q(title__icontains=search) | 
                Q(description__icontains=search)
            )
        
        
        is_active = request.GET.get('is_active', '')
        if is_active:
            forms = forms.filter(is_active=is_active.lower() == 'true')
        
        
        paginator = CustomPagination()
        page = paginator.paginate_queryset(forms, request)
        if page is not None:
            serializer = DynamicFormSerializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)
        
        serializer = DynamicFormSerializer(forms, many=True)
        return Response(serializer.data)
    
    elif request.method == 'POST':
    
        data = request.data.copy()
        if 'participant' not in data:
            data['participant'] = 1
        
        serializer = DynamicFormCreateSerializer(data=data)
        if serializer.is_valid():
            form = serializer.save()
            response_serializer = DynamicFormSerializer(form)
            return Response(response_serializer.data, status=status.HTTP_201_CREATED)
        if not serializer.is_valid():
            print("Form POST validation errors:", serializer.errors)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
@api_view(['GET', 'PUT', 'DELETE'])
@permission_classes([IsAuthenticated])
def dynamic_form_detail_update(request, pk):
  
    form = get_object_or_404(DynamicForm, pk=pk)
    
    if request.method == 'GET':
        serializer = DynamicFormSerializer(form)
        return Response(serializer.data)
    
    elif request.method == 'PUT':
        serializer = DynamicFormCreateSerializer(form, data=request.data)
        if serializer.is_valid():
            form = serializer.save()
            response_serializer = DynamicFormSerializer(form)
            return Response(response_serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    elif request.method == 'DELETE':
        form.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def add_form_field(request, pk):
    
    form = get_object_or_404(DynamicForm, pk=pk)
    
    data = request.data.copy()
    options = data.pop('options', [])
    validation = data.pop('validation', {})
    
    serializer = FormFieldCreateSerializer(data=data)
    
    if serializer.is_valid():
        field = serializer.save(form=form)
        return Response(FormFieldSerializer(field).data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['PUT', 'DELETE'])
@permission_classes([IsAuthenticated])
def form_field_detail(request, pk, field_id):
    
    form = get_object_or_404(DynamicForm, pk=pk)
    field = get_object_or_404(FormField, id=field_id, form=form)
    
    if request.method == 'PUT':
        options = request.data.pop('options', [])
        validation = request.data.pop('validation', {})
        serializer = FormFieldSerializer(
            field, 
            data=request.data, 
            context={'options': options, 'validation': validation}
        )
        if serializer.is_valid():
            field = serializer.save()
            return Response(FormFieldSerializer(field).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    elif request.method == 'DELETE':
        field.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

@handle_api_errors
@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated]) 
def form_submission_list_create(request, pk):
    form = get_object_or_404(DynamicForm, pk=pk)

    if not (request.user.is_staff or request.user.is_superuser):
        if not FormAssignment.objects.filter(user=request.user, form=form, is_active=True).exists():
            return Response({'error': 'You do not have access to this form'}, status=status.HTTP_403_FORBIDDEN)

    if request.method == 'GET':
        if request.user.is_staff or request.user.is_superuser:
            submissions = form.submissions.all()
        else:
            submissions = form.submissions.filter(submitted_by=request.user)
            
        start_date = request.GET.get('start_date')
        end_date = request.GET.get('end_date')
        if start_date:
            submissions = submissions.filter(submitted_at__gte=start_date)
        if end_date:
            submissions = submissions.filter(submitted_at__lte=end_date)
        search = request.GET.get('search', '')
        if search:
            submissions = submissions.filter(Q(submitted_data__icontains=search))

        paginator = CustomPagination()
        page = paginator.paginate_queryset(submissions, request)
        if page is not None:
            serializer = FormSubmissionDetailSerializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)

        serializer = FormSubmissionDetailSerializer(submissions, many=True)
        return Response(serializer.data)

    elif request.method == 'POST':
        if not (request.user.is_staff or request.user.is_superuser):
            if not FormAssignment.objects.filter(user=request.user, form=form, is_active=True).exists():
                return Response({'error': 'You are not assigned to this form'}, status=status.HTTP_403_FORBIDDEN)
        
        try:
            data = request.data.copy()
            data['form'] = form.id

            serializer = FormSubmissionSerializer(data=data, context={'request': request})
            if serializer.is_valid():
                submission = serializer.save()
                return Response(FormSubmissionSerializer(submission).data, status=status.HTTP_201_CREATED)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            traceback.print_exc()
            return Response({'error': str(e)}, status=500)
        
@api_view(['GET', 'PUT', 'DELETE'])
@permission_classes([IsAuthenticated])  
def form_submission_detail(request, pk, submission_id):
    form = get_object_or_404(DynamicForm, pk=pk)
    submission = get_object_or_404(FormSubmission, id=submission_id, form=form)
    
    if not (request.user.is_staff or request.user.is_superuser):
        if not FormAssignment.objects.filter(user=request.user, form=form, is_active=True).exists():
            return Response({'error': 'You do not have access to this form'}, status=status.HTTP_403_FORBIDDEN)
    
    if not (request.user.is_staff or request.user.is_superuser or submission.submitted_by == request.user):
        return Response({'error': 'You can only access your own submissions'}, status=status.HTTP_403_FORBIDDEN)
    
    if request.method == 'GET':
        serializer = FormSubmissionDetailSerializer(submission)
        return Response(serializer.data)
    
    elif request.method == 'PUT':
        if not (request.user.is_staff or request.user.is_superuser or submission.submitted_by == request.user):
            return Response({'error': 'You can only edit your own submissions'}, status=status.HTTP_403_FORBIDDEN)
            
        serializer = FormSubmissionUpdateSerializer(submission, data=request.data)
        if serializer.is_valid():
            submission = serializer.save()
            return Response(FormSubmissionDetailSerializer(submission).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    elif request.method == 'DELETE':
        if not (request.user.is_staff or request.user.is_superuser or submission.submitted_by == request.user):
            return Response({'error': 'You can only delete your own submissions'}, status=status.HTTP_403_FORBIDDEN)
            
        submission.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def bulk_delete_submissions(request, pk):
    form = get_object_or_404(DynamicForm, pk=pk)
    submission_ids = request.data.get('submission_ids', [])
    
    if not submission_ids:
        return Response({'error': 'No submission IDs provided'}, status=status.HTTP_400_BAD_REQUEST)
    
    deleted_count = form.submissions.filter(id__in=submission_ids).delete()[0]
    
    return Response({
        'message': f'{deleted_count} submissions deleted successfully',
        'deleted_count': deleted_count
    })
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_field_types(request):
    field_types = [
        {'value': choice[0], 'label': choice[1]} 
        for choice in FormField.FIELD_TYPES
    ]
    return Response(field_types)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def duplicate_form(request, pk):
    original_form = get_object_or_404(DynamicForm, pk=pk)
    
 
    new_title = f"{original_form.title} (Copy)"
    counter = 1
    while DynamicForm.objects.filter(title=new_title).exists():
        new_title = f"{original_form.title} (Copy {counter})"
        counter += 1
    
    new_form = DynamicForm.objects.create(
        title=new_title,
        description=original_form.description,
        is_active=original_form.is_active
    )
    
    
    for field in original_form.fields.all():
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
            validation = field.validation
            new_field.validation = validation
            new_field.validation.pk = None
            new_field.validation.field = new_field
            new_field.validation.save()
  
    for column in original_form.table_columns.all():
        TableColumn.objects.create(
            form=new_form,
            field_label=column.field_label,
            column_name=column.column_name,
            order=column.order,
            is_visible=column.is_visible
        )
    
    serializer = DynamicFormSerializer(new_form)
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@permission_classes([IsAuthenticated]) 
@parser_classes([MultiPartParser])
def upload_file(request):
    if not request.FILES:
        return Response({'error': 'No file uploaded'}, status=400)
    
    uploaded_file = list(request.FILES.values())[0]
   
    allowed_extensions = ['.jpg', '.jpeg', '.png', '.pdf', '.doc', '.docx']
    file_ext = os.path.splitext(uploaded_file.name)[1].lower()
    
    if file_ext not in allowed_extensions:
        return Response({'error': 'File type not allowed'}, status=400)
    

    if uploaded_file.size > 10 * 1024 * 1024:
        return Response({'error': 'File too large'}, status=400)
    
   
    import uuid
    safe_filename = f"{uuid.uuid4()}{file_ext}"
    
 
    file_path = default_storage.save(f'uploads/{safe_filename}', uploaded_file)
    file_url = default_storage.url(file_path)
    
    return Response({
        'file_url': file_url,
        'file_name': uploaded_file.name,
        'saved_name': safe_filename
    })

@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def form_table_columns(request, pk):
   
    form = get_object_or_404(DynamicForm, pk=pk)
    
    if request.method == 'GET':
        columns = form.table_columns.all()
        serializer = TableColumnSerializer(columns, many=True)
        return Response(serializer.data)
    
    elif request.method == 'POST':
        
        form.table_columns.all().delete()
        
        
        columns_data = request.data.get('columns', [])
        created_columns = []
        
        for column_data in columns_data:
            column_data['form'] = form.id
            serializer = TableColumnSerializer(data=column_data)
            if serializer.is_valid():
                column = serializer.save(form=form)
                created_columns.append(column)
            else:
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        serializer = TableColumnSerializer(created_columns, many=True)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def form_statistics(request, pk):
    form = get_object_or_404(DynamicForm, pk=pk)
    
    stats = {
        'total_submissions': form.submissions.count(),
        'total_fields': form.fields.count(),
        'form_created': form.created_at,
        'last_updated': form.updated_at,
        'recent_submissions': form.submissions.order_by('-submitted_at')[:2].values('id', 'submitted_at'),
        'field_types': list(form.fields.values('field_type').distinct()),
    }
    
    return Response(stats)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def dashboard_stats(request):
    stats = {
        'total_forms': DynamicForm.objects.count(),
        'active_forms': DynamicForm.objects.filter(is_active=True).count(),
        'total_submissions': FormSubmission.objects.count(),
        'total_fields': FormField.objects.count(),
        'recent_forms': DynamicForm.objects.order_by('-created_at')[:5].values('id', 'title', 'created_at'),
        'recent_submissions': FormSubmission.objects.order_by('-submitted_at')[:5].values('id', 'form__title', 'submitted_at'),
    }
    
    return Response(stats)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def organization_level_choices(request):
    choices = [
        {'value': choice[0], 'label': choice[1]} 
        for choice in OrganizationHierarchy.ORGANIZATION_LEVEL_CHOICES
    ]
    return Response(choices)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def parent_level_choices(request):
    choices = [
        {'value': choice[0], 'label': choice[1]} 
        for choice in OrganizationHierarchy.PARENT_LEVEL_CHOICES
    ]
    return Response(choices)

@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def hierarchy_list_create(request):
    if request.method == 'GET':
        page = request.GET.get('page', 1)
        page_size = request.GET.get('page_size', 5)
        
        hierarchies = OrganizationHierarchy.objects.all()
        paginator = Paginator(hierarchies, page_size)
        
        try:
            page_obj = paginator.page(page)
        except:
            page_obj = paginator.page(1)
        
        serializer = OrganizationHierarchySerializer(page_obj, many=True)
        
        return Response({
            'results': serializer.data,
            'count': paginator.count,
            'num_pages': paginator.num_pages,
            'current_page': page_obj.number,
            'has_next': page_obj.has_next(),
            'has_previous': page_obj.has_previous(),
        })

    elif request.method == 'POST':
        serializer = OrganizationHierarchySerializer(data=request.data)
        if serializer.is_valid():
            with transaction.atomic():
                hierarchy = serializer.save()
                return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAuthenticated])
def hierarchy_detail_update_delete(request, pk):
    try:
        hierarchy = OrganizationHierarchy.objects.get(pk=pk)
    except OrganizationHierarchy.DoesNotExist:
        return Response({'error': 'Hierarchy not found'}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        serializer = OrganizationHierarchySerializer(hierarchy)
        return Response(serializer.data)

    elif request.method == 'PUT':
        serializer = OrganizationHierarchySerializer(hierarchy, data=request.data)
        if serializer.is_valid():
            with transaction.atomic():
                updated_hierarchy = serializer.save()

                HierarchyRole.objects.filter(hierarchy=updated_hierarchy).delete()
                roles_data = request.data.get('roles', [])
                for index, role_data in enumerate(roles_data):
                    HierarchyRole.objects.create(
                        hierarchy=updated_hierarchy,
                        role_id=role_data['id'],
                        order=index
                    )

                return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'PATCH':
        serializer = OrganizationHierarchySerializer(hierarchy, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'DELETE':
        hierarchy.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)  
    
@api_view(['PATCH'])
@permission_classes([IsAuthenticated])
def hierarchy_status_update(request, pk):
    try:
        hierarchy = OrganizationHierarchy.objects.get(pk=pk)
    except OrganizationHierarchy.DoesNotExist:
        return Response({'error': 'Hierarchy not found'}, status=status.HTTP_404_NOT_FOUND)
    
    new_status = request.data.get('status')
    if new_status in ['active', 'inactive']:
        hierarchy.status = new_status
        hierarchy.save()
        return Response({'status': hierarchy.status})
    
    return Response({'error': 'Invalid status'}, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def hierarchy_roles_detail(request, pk):
    try:
        hierarchy = OrganizationHierarchy.objects.get(pk=pk)
    except OrganizationHierarchy.DoesNotExist:
        return Response({'error': 'Hierarchy not found'}, status=status.HTTP_404_NOT_FOUND)
    
    hierarchy_roles = HierarchyRole.objects.filter(hierarchy=hierarchy).select_related('role')
    roles_data = [
        {
            'id': hr.role.id,
            'name': hr.role.name,
            'order': hr.order
        }
        for hr in hierarchy_roles
    ]
    
    return Response(roles_data)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def organization_level_choices(request):
    return Response([
        {"value": key, "label": value}
        for key, value in OrganizationHierarchy.ORGANIZATION_LEVEL_CHOICES
    ])

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def parent_level_choices(request):
    return Response([
        {"value": key, "label": value}
        for key, value in OrganizationHierarchy.PARENT_LEVEL_CHOICES
    ])

@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def admin_user_list_create(request):
    if request.method == 'GET':
        admins = User.objects.filter(is_staff=True, is_superuser=True)
        serializer = AdminUserSerializer(admins, many=True)
        return Response(serializer.data)

    elif request.method == 'POST':
        serializer = AdminUserSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(is_staff=True, is_superuser=True)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET', 'PUT'])
@permission_classes([IsAuthenticated])
def admin_user_detail(request, pk):
    try:
        user = User.objects.get(pk=pk, is_staff=True, is_superuser=True)
    except User.DoesNotExist:
        return Response({'error': 'Admin user not found'}, status=404)

    if request.method == 'GET':
        serializer = AdminUserSerializer(user)
        return Response(serializer.data)

    elif request.method == 'PUT':
        serializer = AdminUserSerializer(user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=400)

@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def admin_user_delete(request, pk):
    try:
        user = User.objects.get(pk=pk, is_staff=True, is_superuser=True)
    except User.DoesNotExist:
        return Response({'error': 'Admin user not found'}, status=404)

    user.delete()
    return Response({'message': 'Admin user deleted successfully'}, status=200)

@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def donor_list_create(request):
    if request.method == 'GET':
        donors = Donor.objects.all()
        serializer = DonorSerializer(donors, many=True)
        return Response(serializer.data)

    elif request.method == 'POST':
        serializer = DonorSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=201)
        print("Donor POST validation error:", serializer.errors)
        return Response(serializer.errors, status=400)

@api_view(['GET', 'PUT', 'DELETE'])
@permission_classes([IsAuthenticated])
def donor_detail_update_delete(request, pk):
    try:
        donor = Donor.objects.get(pk=pk)
    except Donor.DoesNotExist:
        return Response({'error': 'Donor not found'}, status=404)

    if request.method == 'GET':
        serializer = DonorSerializer(donor)
        return Response(serializer.data)

    elif request.method == 'PUT':
        serializer = DonorSerializer(donor, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=400)

    elif request.method == 'DELETE':
        donor.delete()
        return Response(status=204)



@api_view(['GET', 'POST'])
def new_project_list_create(request):
    if request.method == 'GET':
        projects = NewProject.objects.all()
        serializer = NewProjectSerializer(projects, many=True)
        return Response(serializer.data)

    elif request.method == 'POST':
        serializer = NewProjectSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT', 'DELETE'])
def new_project_detail_update_delete(request, pk):
    project = get_object_or_404(NewProject, pk=pk)

    if request.method == 'GET':
        serializer = NewProjectSerializer(project)
        return Response(serializer.data)

    elif request.method == 'PUT':
        serializer = NewProjectSerializer(project, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'DELETE':
        project.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['GET'])
def all_project_owners(request):
    users = User.objects.filter(is_active=True).order_by('username')
    serializer = UserSerializer(users, many=True)
    return Response(serializer.data)

@api_view(['GET', 'POST'])
def project_indicators(request, project_id):
    if request.method == 'GET':
        indicators = Indicator.objects.filter(project_id=project_id).order_by('s_no')
        serializer = IndicatorSerializer(indicators, many=True)
        return Response(serializer.data)

    elif request.method == 'POST':
        data = request.data.copy()
        data['project'] = project_id

        last_sno = Indicator.objects.filter(project_id=project_id).aggregate(models.Max('s_no'))['s_no__max'] or 0
        data['s_no'] = last_sno + 1

        serializer = IndicatorSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def all_indicators(request):
    indicators = Indicator.objects.all().order_by('s_no')
    serializer = IndicatorSerializer(indicators, many=True)
    return Response(serializer.data)

@api_view(['DELETE', 'PUT', 'GET'])
def indicator_detail(request, pk):
    try:
        indicator = Indicator.objects.get(pk=pk)
    except Indicator.DoesNotExist:
        return Response({'error': 'Indicator not found'}, status=404)

    if request.method == 'GET':
        serializer = IndicatorSerializer(indicator)
        return Response(serializer.data)

    elif request.method == 'PUT':
        serializer = IndicatorSerializer(indicator, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=400)

    elif request.method == 'DELETE':
        indicator.delete()
        return Response({'message': 'Deleted successfully'}, status=204)

@api_view(['GET'])
def check_indicator_exists(request, pk):
    if not Indicator.objects.filter(pk=pk).exists():
        return Response({'valid': False}, status=404)
    return Response({'valid': True})



@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_states(request):
    states = State.objects.all()
    serializer = StateSerializer(states, many=True)
    return Response(serializer.data)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_districts(request, state_id):
    try:
        state = State.objects.get(id=state_id)
        districts = District.objects.filter(state=state)
        serializer = DistrictSerializer(districts, many=True)
        return Response(serializer.data)
    except State.DoesNotExist:
        return Response({'error': 'State not found'}, status=404)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_blocks(request, district_id):
    try:
        district = District.objects.get(id=district_id)
        blocks = Block.objects.filter(district=district)
        serializer = BlockSerializer(blocks, many=True)
        return Response(serializer.data)
    except District.DoesNotExist:
        return Response({'error': 'District not found'}, status=404)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_gram_panchayats(request, block_id):
    try:
        block = Block.objects.get(id=block_id)
        gram_panchayats = GramPanchayat.objects.filter(block=block)
        serializer = GramPanchayatSerializer(gram_panchayats, many=True)
        return Response(serializer.data)
    except Block.DoesNotExist:
        return Response({'error': 'Block not found'}, status=404)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_villages(request, gram_panchayat_id):
    try:
        gram_panchayat = GramPanchayat.objects.get(id=gram_panchayat_id)
        villages = Village.objects.filter(gram_panchayat=gram_panchayat)
        serializer = VillageSerializer(villages, many=True)
        return Response(serializer.data)
    except GramPanchayat.DoesNotExist:
        return Response({'error': 'Gram Panchayat not found'}, status=404)

@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def user_assignment_list_create(request, indicator_id):
    indicator = get_object_or_404(Indicator, pk=indicator_id)

    if request.method == 'GET':
        assignments = indicator.assignments.select_related(
            'user', 'state', 'district', 'block', 'gram_panchayat', 'village'
        )
        serializer = UserAssignmentSerializer(assignments, many=True)
        return Response(serializer.data)

    serializer = UserAssignmentSerializer(data={**request.data, 'indicator': indicator_id})
    if serializer.is_valid():
        user = serializer.validated_data['user']
        organization_level = serializer.validated_data['organization_level']
        state = serializer.validated_data.get('state')
        district = serializer.validated_data.get('district')
        block = serializer.validated_data.get('block')
        gram_panchayat = serializer.validated_data.get('gram_panchayat')
        village = serializer.validated_data.get('village')
        
        existing_assignment = UserAssignment.objects.filter(
            indicator=indicator,
            user=user,
            organization_level=organization_level,
            state=state,
            district=district,
            block=block,
            gram_panchayat=gram_panchayat,
            village=village
        ).exists()
        
        if existing_assignment:
            return Response(
                {"detail": "This user is already assigned to this indicator and location."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        assignment = serializer.save()
        return Response(UserAssignmentSerializer(assignment).data, status=status.HTTP_201_CREATED)

    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET', 'PUT', 'DELETE'])  
@permission_classes([IsAuthenticated])
def user_assignment_detail(request, pk):
    try:
        assignment = UserAssignment.objects.select_related(
            'user', 'indicator', 'state', 'district', 'block', 'gram_panchayat', 'village'
        ).get(pk=pk) 
    except UserAssignment.DoesNotExist:
        return Response({'error': 'Assignment not found'}, status=404)

    if request.method == 'GET':
        serializer = UserAssignmentSerializer(assignment)
        return Response(serializer.data)

    elif request.method == 'PUT':
        serializer = UserAssignmentSerializer(assignment, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(UserAssignmentSerializer(assignment).data)
        return Response(serializer.errors, status=400)

    elif request.method == 'DELETE':
        assignment.delete()
        return Response(status=204)

@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def user_assignment_delete(request, pk):
    try:
        assignment = UserAssignment.objects.get(pk=pk)
        assignment.delete()
        return Response(status=204)
    except UserAssignment.DoesNotExist:
        return Response({'error': 'Assignment not found'}, status=404)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def dropdown_users_levels(request):
    users = User.objects.filter(is_active=True).order_by('first_name', 'last_name').values(
        'id', 'first_name', 'last_name', 'username', 'email'
    )
    
    organization_levels = [
        {'value': 'state', 'label': 'State'},
        {'value': 'district', 'label': 'District'},
        {'value': 'block', 'label': 'Block'},
        {'value': 'gram_panchayat', 'label': 'Gram Panchayat'},
        {'value': 'village', 'label': 'Village'},
    ]
    
    return Response({
        'users': list(users), 
        'organization_levels': organization_levels
    })

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def user_accessible_locations(request, user_id):
    try:
        user = User.objects.get(id=user_id)
        assignments = UserAssignment.objects.filter(user=user).select_related(
            'state', 'district', 'block', 'gram_panchayat', 'village'
        )
        
        accessible_locations = []
        for assignment in assignments:
            location_data = {
                'organization_level': assignment.organization_level,
                'state': StateSerializer(assignment.state).data if assignment.state else None,
                'district': DistrictSerializer(assignment.district).data if assignment.district else None,
                'block': BlockSerializer(assignment.block).data if assignment.block else None,
                'gram_panchayat': GramPanchayatSerializer(assignment.gram_panchayat).data if assignment.gram_panchayat else None,
                'village': VillageSerializer(assignment.village).data if assignment.village else None,
            }
            accessible_locations.append(location_data)
        
        return Response(accessible_locations)
    except User.DoesNotExist:
        return Response({'error': 'User not found'}, status=404)
    
@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def assignment_create_generic(request):
    if request.method == 'POST':
        serializer = UserAssignmentSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=201)
        return Response(serializer.errors, status=400)

class AssignmentByIndicatorView(APIView):
    def post(self, request, indicator_id):
        data = request.data.copy()
        data['indicator'] = indicator_id  
        serializer = UserAssignmentSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def beneficiary_data(request):
    
    forms = DynamicForm.objects.select_related('participant').prefetch_related('submissions', 'fields')
    
    participant_data = defaultdict(lambda: {
        'participant_id': None,
        'participant_name': '',
        'forms': [],
        'total_submissions': 0,
        'submissions': []
    })
    
    for form in forms:
        participant_name = form.participant.name if form.participant else 'Unknown'
        participant_id = form.participant.id if form.participant else None
        
        submissions = form.submissions.all()
        
        participant_data[participant_name]['participant_id'] = participant_id
        participant_data[participant_name]['participant_name'] = participant_name
        participant_data[participant_name]['forms'].append({
            'id': form.id,
            'title': form.title,
            'description': form.description,
            'created_at': form.created_at,
            'updated_at': form.updated_at,
            'is_active': form.is_active,
            'submission_count': submissions.count(),
            'fields': [
                {
                    'id': field.id,
                    'label': field.label,
                    'field_type': field.field_type,
                    'is_required': field.is_required,
                    'show_in_table': field.show_in_table,
                    'order': field.order
                }
                for field in form.fields.all().order_by('order')
            ]
        })
        
        for submission in submissions:
            participant_data[participant_name]['submissions'].append({
                'id': submission.id,
                'form_id': form.id,
                'form_title': form.title,
                'submitted_data': submission.submitted_data,
                'submitted_at': submission.submitted_at,
                'ip_address': submission.ip_address
            })
        
        participant_data[participant_name]['total_submissions'] += submissions.count()
    
    result = dict(participant_data)
    
    return Response(result)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def beneficiary_stats(request):
    
    participant_stats = Participant.objects.annotate(
        form_count=Count('dynamicform'),
        submission_count=Count('dynamicform__submissions')
    ).values('id', 'name', 'form_count', 'submission_count')
    
    total_participants = Participant.objects.count()
    total_forms = DynamicForm.objects.count()
    total_submissions = FormSubmission.objects.count()
    active_forms = DynamicForm.objects.filter(is_active=True).count()
    
    recent_submissions = FormSubmission.objects.select_related('form', 'form__participant').order_by('-submitted_at')[:2]
    recent_activity = []
    
    for submission in recent_submissions:
        recent_activity.append({
            'id': submission.id,
            'form_title': submission.form.title,
            'participant_name': submission.form.participant.name if submission.form.participant else 'Unknown',
            'submitted_at': submission.submitted_at,
            'form_id': submission.form.id
        })
    
    participant_submission_stats = []
    for participant in Participant.objects.all():
        submission_count = FormSubmission.objects.filter(form__participant=participant).count()
        participant_submission_stats.append({
            'participant_name': participant.name,
            'submission_count': submission_count,
            'form_count': participant.dynamicform_set.count()
        })
    
    return Response({
        'total_participants': total_participants,
        'total_forms': total_forms,
        'total_submissions': total_submissions,
        'active_forms': active_forms,
        'participant_stats': list(participant_stats),
        'recent_activity': recent_activity,
        'participant_submission_stats': participant_submission_stats
    })

@api_view(['GET'])
@permission_classes([IsAuthenticated])

def beneficiary_export_data(request):
    participant_type = request.GET.get('participant_type', 'all')

    submissions_query = FormSubmission.objects.select_related('form', 'form__participant')
    if participant_type != 'all':
        submissions_query = submissions_query.filter(form__participant__name=participant_type)

    submissions = list(submissions_query)

    all_field_labels = set()
    for submission in submissions:
        submitted_data = submission.submitted_data or {}
        all_field_labels.update(submitted_data.keys())

    all_field_labels = sorted(list(all_field_labels))

    output = io.BytesIO()
    workbook = xlsxwriter.Workbook(output, {'in_memory': True})
    worksheet = workbook.add_worksheet('Beneficiary Data')

    header = ['Form Title', 'Participant Type', 'Submission Date'] + all_field_labels
    worksheet.write_row(0, 0, header)

    for row_num, submission in enumerate(submissions, start=1):
        form_title = submission.form.title
        participant = submission.form.participant.name if submission.form.participant else 'Unknown'
        submitted_at = submission.submitted_at.strftime('%Y-%m-%d %H:%M')
        submitted_data = submission.submitted_data or {}

        row = [form_title, participant, submitted_at]
        for field in all_field_labels:
            row.append(submitted_data.get(field, ''))

        worksheet.write_row(row_num, 0, row)

    workbook.close()
    output.seek(0)

    response = HttpResponse(output.read(),
    content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename=beneficiary_data.xlsx'
    return response


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def beneficiary_search(request):
    search_query = request.GET.get('search', '')
    participant_type = request.GET.get('participant_type', 'all')

    if not search_query:
        return Response({'results': []})

    forms_query = DynamicForm.objects.select_related('participant')
    submissions_query = FormSubmission.objects.select_related('form', 'form__participant')

    if participant_type != 'all':
        forms_query = forms_query.filter(participant__name=participant_type)
        submissions_query = submissions_query.filter(form__participant__name=participant_type)

    matching_forms = forms_query.filter(
        Q(title__icontains=search_query) |
        Q(description__icontains=search_query)
    )

    matching_submissions = submissions_query.filter(
        Q(submitted_data__icontains=search_query)  
    )[:20]

    results = {
        'forms': [
            {
                'id': form.id,
                'title': form.title,
                'description': form.description,
                'participant_name': form.participant.name if form.participant else 'Unknown',
                'created_at': form.created_at,
                'type': 'form'
            }
            for form in matching_forms
        ],
        'submissions': [
            {
                'id': submission.id,
                'form_title': submission.form.title,
                'participant_name': submission.form.participant.name if submission.form.participant else 'Unknown',
                'submitted_at': submission.submitted_at,
                'submitted_data': submission.submitted_data,
                'type': 'submission'
            }
            for submission in matching_submissions
        ]
    }

    return Response(results)


@api_view(['GET'])
@permission_classes([IsAuthenticated]) 
def check_admin_exists(request):
    admin_exists = User.objects.filter(is_staff=True, is_superuser=True).exists()
    return Response({'admin_exists': admin_exists})

@api_view(['POST'])
@permission_classes([IsAuthenticated]) 
def create_first_admin(request):
    
    if User.objects.filter(is_staff=True, is_superuser=True).exists():
        return Response(
            {'error': 'Admin user already exists'}, 
            status=status.HTTP_400_BAD_REQUEST
        )
    
    serializer = AdminUserSerializer(data=request.data)
    if serializer.is_valid():
   
        user = User.objects.create_user(
            username=serializer.validated_data['username'],
            email=serializer.validated_data.get('email', ''),
            password=serializer.validated_data['password'],
            first_name=serializer.validated_data.get('first_name', ''),
            last_name=serializer.validated_data.get('last_name', '')
        )
        user.is_staff = True
        user.is_superuser = True
        user.save()
      
        token, created = Token.objects.get_or_create(user=user)
        
        return Response({
            'token': token.key,
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'first_name': user.first_name,
                'last_name': user.last_name
            },
            'message': 'First admin created successfully'
        }, status=status.HTTP_201_CREATED)
    
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def export_form_data(request, pk):
    try:
        form = DynamicForm.objects.get(pk=pk)
        submissions = form.submissions.all()

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Submission ID', 'Submitted At'])  
        for submission in submissions:
            writer.writerow([submission.id, submission.submitted_at])

        response = HttpResponse(output.getvalue(), content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="form_{pk}_export.csv"'
        return response

    except DynamicForm.DoesNotExist:
        return Response({'error': 'Form not found'}, status=404)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def form_assignment_page_data(request):
    if not request.user.is_staff:
        return Response({'error': 'Admin access required'}, status=status.HTTP_403_FORBIDDEN)
    
    users = User.objects.filter(is_staff=True).exclude(is_superuser=True).select_related('userprofile').order_by('first_name', 'username')
    
    print(f"Found {users.count()} staff users for form assignment")  
    
    users_data = []
    for user in users:
        try:
            profile = user.userprofile
            users_data.append({
                'id': user.id,
                'username': user.username,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'email': user.email,
                'staff_id': profile.staff_id if profile else None,
                'designation': profile.designation if profile else None,
                'mobile': profile.mobile if profile else None,
            })
        except UserProfile.DoesNotExist:
            users_data.append({
                'id': user.id,
                'username': user.username,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'email': user.email,
                'staff_id': None,
                'designation': None,
                'mobile': None,
            })
    
    forms = DynamicForm.objects.filter(is_active=True).order_by('title')
    form_serializer = DynamicFormSerializer(forms, many=True)
    
    return Response({
        'users': users_data,
        'forms': form_serializer.data
    })

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def assign_forms_to_user(request):
    if not request.user.is_staff:
        return Response({'error': 'Admin access required'}, status=status.HTTP_403_FORBIDDEN)
    
    serializer = AssignFormsSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    user_id = serializer.validated_data['user_id']
    form_ids = serializer.validated_data['form_ids']
    
    try:
        user = User.objects.get(id=user_id, is_staff=True)
        print(f"Found staff user: {user.username}")
    except User.DoesNotExist:
        return Response({'error': 'Staff user not found'}, status=status.HTTP_404_NOT_FOUND)
    
    FormAssignment.objects.filter(user=user).delete()
    
    assignments = []
    for form_id in form_ids:
        try:
            form = DynamicForm.objects.get(id=form_id, is_active=True)
            assignment = FormAssignment.objects.create(
                user=user,
                form=form,
                assigned_by=request.user,
                notes=""  
            )
            assignments.append(assignment)
        except DynamicForm.DoesNotExist:
            continue
    
    return Response({
        'message': f'{len(assignments)} forms assigned to {user.get_full_name() or user.username}',
        'assignments': FormAssignmentSerializer(assignments, many=True).data
    }, status=status.HTTP_201_CREATED)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def user_assigned_forms(request, user_id=None):
    if request.user.is_staff and user_id:
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
    else:
        user = request.user
    
    assignments = FormAssignment.objects.filter(
        user=user, 
        is_active=True,
        form__is_active=True
    ).select_related('form')
    
    forms_data = []
    for assignment in assignments:
        form_data = DynamicFormSerializer(assignment.form).data
        form_data['assigned_at'] = assignment.assigned_at
        forms_data.append(form_data)
    
    return Response({
        'user': UserSerializer(user).data,
        'assigned_forms': forms_data
    }) 


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def remove_form_assignment(request, assignment_id):
    if not request.user.is_staff:
        return Response({'error': 'Admin access required'}, status=status.HTTP_403_FORBIDDEN)
    
    try:
        assignment = FormAssignment.objects.get(id=assignment_id)
        assignment.delete()
        return Response({'message': 'Assignment removed successfully'})
    except FormAssignment.DoesNotExist:
        return Response({'error': 'Assignment not found'}, status=status.HTTP_404_NOT_FOUND)

 
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def all_form_assignments(request):
    if not request.user.is_staff:
        return Response({'error': 'Admin access required'}, status=status.HTTP_403_FORBIDDEN)
    
    assignments = FormAssignment.objects.all().select_related('user', 'form', 'assigned_by')
    serializer = FormAssignmentSerializer(assignments, many=True)
    return Response(serializer.data)
   

@api_view(['POST'])
@permission_classes([AllowAny])
def user_login(request):
    username = request.data.get('username')
    password = request.data.get('password')
    
    if not username or not password:
        return Response({
            'error': 'Username and password are required'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    user = authenticate(username=username, password=password)
    
    if user:
        token, created = Token.objects.get_or_create(user=user)
        return Response({
            'token': token.key,
            'user': UserSerializer(user).data,
            'message': 'Login successful'
        })
    else:
        return Response({
            'error': 'Invalid credentials'
        }, status=status.HTTP_401_UNAUTHORIZED)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def user_logout(request):
    try:
        request.user.auth_token.delete()
        return Response({'message': 'Logged out successfully'})
    except:
        return Response({'error': 'Error logging out'}, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def user_profile(request):
    return Response({
        'user': UserSerializer(request.user).data
    })

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def user_dashboard(request):
    assignments = FormAssignment.objects.filter(
        user=request.user, 
        is_active=True,
        form__is_active=True
    ).select_related('form')
    
    assigned_forms = []
    for assignment in assignments:
        form_data = {
            'id': assignment.form.id,
            'title': assignment.form.title,
            'description': assignment.form.description,
            'assigned_at': assignment.assigned_at,
            'submission_count': assignment.form.submissions.count()
        }
        assigned_forms.append(form_data)
    
    return Response({
        'user': UserSerializer(request.user).data,
        'assigned_forms': assigned_forms,
        'total_forms': len(assigned_forms)
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def user_form_detail(request, form_id):


    try:
        assignment = FormAssignment.objects.get(
            user=request.user,
            form_id=form_id,
            is_active=True,
            form__is_active=True
        )
    except FormAssignment.DoesNotExist:
        return Response({'error': 'Form not assigned to you'}, status=status.HTTP_403_FORBIDDEN)
    
    serializer = DynamicFormSerializer(assignment.form)
    return Response(serializer.data)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def user_submit_form(request, form_id):
  
    try:
        assignment = FormAssignment.objects.get(
            user=request.user,
            form_id=form_id,
            is_active=True,
            form__is_active=True
        )
    except FormAssignment.DoesNotExist:
        return Response({'error': 'Form not assigned to you'}, status=status.HTTP_403_FORBIDDEN)
    
    data = request.data.copy()
    data['form'] = form_id
    
    serializer = FormSubmissionSerializer(data=data, context={'request': request})
    if serializer.is_valid():
        submission = serializer.save()
        return Response(FormSubmissionSerializer(submission).data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def user_my_submissions(request, form_id):
    try:
        assignment = FormAssignment.objects.get(
            user=request.user,
            form_id=form_id,
            is_active=True,
            form__is_active=True
        )
    except FormAssignment.DoesNotExist:
        return Response({'error': 'Form not assigned to you'}, status=status.HTTP_403_FORBIDDEN)
    
    submissions = FormSubmission.objects.filter(
        form_id=form_id,
        submitted_by=request.user
    )
    
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    if start_date:
        submissions = submissions.filter(submitted_at__gte=start_date)
    if end_date:
        submissions = submissions.filter(submitted_at__lte=end_date)
    search = request.GET.get('search', '')
    if search:
        submissions = submissions.filter(Q(submitted_data__icontains=search))

    paginator = CustomPagination()
    page = paginator.paginate_queryset(submissions, request)
    if page is not None:
        serializer = FormSubmissionDetailSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    serializer = FormSubmissionDetailSerializer(submissions, many=True)
    return Response(serializer.data)