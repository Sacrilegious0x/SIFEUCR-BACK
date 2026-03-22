from django.urls import path

from .views import (
    MeView, 
    ActiveUnitView, 
    LoginWithCookiesView, 
    RefreshTokenWithCookiesView, 
    LogoutView,
    UsersListView,
)


urlpatterns = [
    path('me/', MeView.as_view(), name='me'),
    path('active-unit/', ActiveUnitView.as_view(), name='active_unit'),
    path('token/', LoginWithCookiesView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', RefreshTokenWithCookiesView.as_view(), name='token_refresh'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('users/', UsersListView.as_view(), name='users_list'),
]