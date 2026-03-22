from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, AuthenticationFailed
from rest_framework.exceptions import AuthenticationFailed as DRFAuthenticationFailed


class CookieJWTAuthentication(JWTAuthentication):
    """
    Autentica usando JWT desde cookies httpOnly en lugar de headers.
    
    Lee el access_token desde request.COOKIES.get('access_token')
    en lugar de esperar Authorization: Bearer <token>
    """

    def get_validated_token(self, raw_token):
        """
        Valida el token usando el método parent de JWTAuthentication.
        """
        try:
            return super().get_validated_token(raw_token)
        except InvalidToken as e:
            raise DRFAuthenticationFailed(f"Token inválido: {str(e)}")

    def authenticate(self, request):
        """
        Lee el token desde la cookie 'access_token' en lugar del header Authorization.
        """
        # Obtener token desde cookies
        access_token = request.COOKIES.get('access_token')

        if not access_token:
            # No hay autenticación por cookie; devolver None para que continúe
            # con otras autenticaciones (si las hay)
            return None

        try:
            validated_token = self.get_validated_token(access_token)
            user = self.get_user(validated_token)
            return (user, validated_token)
        except DRFAuthenticationFailed:
            raise
        except Exception as e:
            raise DRFAuthenticationFailed(f"Error en autenticación: {str(e)}")
