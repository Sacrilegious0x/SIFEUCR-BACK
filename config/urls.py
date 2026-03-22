from django.contrib import admin
from django.urls import path, include
from core import views as core_views
# from rest_framework_simplejwt.views import (
#     TokenObtainPairView,
#     TokenRefreshView,
# )



urlpatterns = [

    path('api/v1/auth/', include("accounts.urls")),
    path('api/v1/core/', include("core.urls")),
    path('api/v1/suppliers/', include("suppliers.urls")),
    path("admin/", admin.site.urls),
    path("accounts/", include("django.contrib.auth.urls")),

    path("api/v1/service_purchases/", include("service_purchases.urls")),
    path("assets/", include("assets.urls")),
]
