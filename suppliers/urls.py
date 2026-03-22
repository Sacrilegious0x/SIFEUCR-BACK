# suppliers/urls.py
from django.urls import path

from suppliers.views import SupplierListView
from . import views

app_name = "suppliers"

urlpatterns = [
    path("review_inbox", views.SupplierReviewInboxView.as_view(), name="supplier_review_inbox"),
    path("request/<int:pk>/review",views.ReviewSupplierChangeRequestView.as_view(),name="supplier_change_request_review"),
    path("", SupplierListView.as_view(), name="supplier-list"),
    path("new", views.NewSupplier.as_view(), name="supplier-create-request"),
    path("request/<int:request_id>/details", views.SupplierUpdateRequestDetailsView.as_view(), name="supplier-change-request-detail"),
    path("my_requests", views.SupplierChangeRequestListView.as_view(), name="my-supplier-change-request-list"),
    path("<int:supplier_id>/edit", views.SupplierEditView.as_view(), name="supplier_edit"),
    path("request/<int:request_id>/edit", views.EditSupplierChangeRequestView.as_view(), name="supplier_edit_request"),
    path("<int:supplier_id>/details", views.SupplierDetailsView.as_view(), name="supplier_details"),
]
