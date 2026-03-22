from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework import status
from .serializers import SetActiveUnitSerializer
from core.services import get_active_executing_unit
from core.session import get_user_units
from rest_framework.generics import GenericAPIView
from rest_framework.parsers import JSONParser
from django.contrib.auth import authenticate
from rest_framework_simplejwt.tokens import RefreshToken, TokenError
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        units = get_user_units(user)

        try:
            active = get_active_executing_unit(request)
        except Exception:
            active = None

        return Response({
            "id": user.id,
            "username": user.get_username(),
            "active_unit": {"id": active.id, "name": active.name, "acronym": active.acronym} if active else None,
            "units": [{"id": x.id, "name": x.name, "acronym": x.acronym} for x in units],
        })
    


class ActiveUnitView(GenericAPIView):
    """
    GET  -> devuelve unidad activa actual + unidades disponibles del usuario
    POST -> setea unidad activa
    """
    permission_classes = [IsAuthenticated]
    serializer_class = SetActiveUnitSerializer

    # Esto hace que el navegador pueda mostrar un formulario (FormParser)
    # pero también acepte JSON (JSONParser).
    parser_classes = [JSONParser]


    def get(self, request):
        units_qs = get_user_units(request.user).only("id", "name", "acronym").order_by("name")

        try:
            active = get_active_executing_unit(request)
        except Exception:
            active = None

        return Response({
            "active_unit": {
                "id": active.id, 
                "name": active.name,
                "acronym": active.acronym
            } if active else None,
            "units": [
                {
                    "id": u.id, 
                    "name": u.name,
                    "acronym": u.acronym
                } for u in units_qs
            ],
        })


    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        unit_id = serializer.validated_data["unit_id"]
        units_qs = get_user_units(request.user)

        unit = units_qs.filter(id=unit_id).only("id", "name", "acronym").first()
        if unit is None:
            return Response(
                {"detail": "No tenés acceso a esa unidad."},
                status=status.HTTP_403_FORBIDDEN,
            )

        request.session["active_executing_unit_id"] = unit.id

        return Response({
            "ok": True,
            "active_unit": {
                "id": unit.id, 
                "name": unit.name,
                "acronym": unit.acronym
            },
        }, status=status.HTTP_200_OK)


@method_decorator(csrf_exempt, name='dispatch')
class LoginWithCookiesView(APIView):
    """
    POST /api/v1/auth/token/
    Autentica con username/password y devuelve tokens en cookies httpOnly.
    
    Body JSON: { "username", "password" }
    Response: { "ok": true }
    Cookies: access_token, refresh_token (ambos httpOnly)
    """
    permission_classes = []

    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')

        if not username or not password:
            return Response(
                {"detail": "username y password son requeridos"},
                status=status.HTTP_400_BAD_REQUEST
            )

        user = authenticate(username=username, password=password)
        if user is None:
            return Response(
                {"detail": "Credenciales inválidas"},
                status=status.HTTP_401_UNAUTHORIZED
            )

        # Generar tokens
        refresh = RefreshToken.for_user(user)
        access = refresh.access_token

        # Crear respuesta
        response = Response({"ok": True}, status=status.HTTP_200_OK)

        # Setear cookies httpOnly
        response.set_cookie(
            'access_token',
            str(access),
            httponly=True,
            secure=False,  # En dev; cambiar a True en producción con HTTPS
            samesite='Lax',
            max_age=8 * 60 * 60,  # 8 horas
        )
        response.set_cookie(
            'refresh_token',
            str(refresh),
            httponly=True,
            secure=False,  # En dev; cambiar a True en producción con HTTPS
            samesite='Lax',
            max_age=7 * 24 * 60 * 60,  # 7 días
        )

        return response


@method_decorator(csrf_exempt, name='dispatch')
class RefreshTokenWithCookiesView(APIView):
    """
    POST /api/v1/auth/token/refresh/
    Lee refresh_token desde cookies, genera nuevo access_token, lo devuelve en cookie.
    
    Response: { "ok": true }
    Cookies: access_token (nuevo, httpOnly)
    """
    permission_classes = []

    def post(self, request):
        refresh_token = request.COOKIES.get('refresh_token')

        if not refresh_token:
            return Response(
                {"detail": "refresh_token no encontrado en cookies"},
                status=status.HTTP_401_UNAUTHORIZED
            )

        try:
            refresh = RefreshToken(refresh_token)
            access = refresh.access_token
        except TokenError as e:
            return Response(
                {"detail": f"Token inválido: {str(e)}"},
                status=status.HTTP_401_UNAUTHORIZED
            )

        # Crear respuesta
        response = Response({"ok": True}, status=status.HTTP_200_OK)

        # Setear nuevo access_token en cookie
        response.set_cookie(
            'access_token',
            str(access),
            httponly=True,
            secure=False,  # En dev; cambiar a True en producción
            samesite='Lax',
            max_age=8 * 60 * 60,  # 8 horas
        )

        return response


@method_decorator(csrf_exempt, name='dispatch')
class LogoutView(APIView):
    """
    POST /api/v1/auth/logout/
    Elimina las cookies de autenticación.
    
    Response: { "ok": true }
    Cookies: access_token y refresh_token se eliminan
    """
    permission_classes = []

    def post(self, request):
        response = Response({"ok": True}, status=status.HTTP_200_OK)

        # Eliminar cookies
        response.delete_cookie('access_token')
        response.delete_cookie('refresh_token')

        return response


class UsersListView(APIView):
    """
    GET /api/v1/auth/users/
    Lista todos los usuarios del sistema.
    
    Requiere permisos de administrador.
    """
    permission_classes = [IsAuthenticated, IsAdminUser]

    def get(self, request):
        from django.contrib.auth.models import User
        
        users = User.objects.all().order_by('username')
        user_data = []
        
        for user in users:
            user_data.append({
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "is_active": user.is_active,
                "is_staff": user.is_staff,
                "is_superuser": user.is_superuser,
                "date_joined": user.date_joined,
                "last_login": user.last_login,
            })
        
        return Response(user_data, status=status.HTTP_200_OK)
    
