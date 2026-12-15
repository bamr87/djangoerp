from django.contrib.auth.models import User
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, permissions, viewsets
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import AuditLog, UserRole
from .permissions import IsAdmin, IsAdminOrSelf
from .serializers import AuditLogSerializer, CustomTokenObtainPairSerializer, UserRoleSerializer, UserSerializer


class CustomTokenObtainPairView(TokenObtainPairView):
    """
    Sign in with a username and password; returns an access and a refresh token with the user's profile and role.

    Rate-limited per client address under the `auth` scope (`API_THROTTLE_AUTH`), so passwords cannot be guessed at
    the speed of the network.
    """
    serializer_class = CustomTokenObtainPairSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'auth'


class ThrottledTokenRefreshView(TokenRefreshView):
    """
    Exchange a refresh token for a new access token.

    Rate-limited per client address under the `auth` scope (`API_THROTTLE_AUTH`), like sign-in.
    """
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'auth'


class UserViewSet(viewsets.ModelViewSet):
    """
    API endpoint for user management
    """
    queryset = User.objects.all().order_by('-date_joined')
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminOrSelf]
    filter_backends = [filters.SearchFilter, DjangoFilterBackend]
    search_fields = ['username', 'email', 'first_name', 'last_name']
    filterset_fields = ['is_active']


class UserRoleViewSet(viewsets.ModelViewSet):
    """
    API endpoint for user roles
    """
    queryset = UserRole.objects.all()
    serializer_class = UserRoleSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdmin]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['role']


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    API endpoint for audit logs (read-only)
    """
    queryset = AuditLog.objects.all().order_by('-timestamp')
    serializer_class = AuditLogSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdmin]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['user', 'action', 'model_name']
    search_fields = ['object_repr', 'details']
