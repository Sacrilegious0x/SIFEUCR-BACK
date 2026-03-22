from django.urls import path
from .views import DashboardView, UnitsListView


urlpatterns = [
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
    path("units/", UnitsListView.as_view(), name="units_list"),
]