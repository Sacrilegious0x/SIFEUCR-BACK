# service_purchases/urls.py
from django.urls import path
from .views import request, review


app_name = "service_purchases"

urlpatterns = [
    path("requests/<int:request_id>/confirm/", request.ConfirmServiceRequestView.as_view(), name="spr_confirm"),
    path("new/<int:request_id>/submit/", request.ConfirmServiceRequestView.as_view(), name="submit_service_request"),
    path("new/<int:supplier_id>/", request.NewServiceRequestView.as_view(), name="spr_new"),
    path("requests/<int:request_id>/details/", request.ServicePurchaseRequestDetailView.as_view(), name="spr_details"),
    path("requests/<int:request_id>/edit/", request.EditServiceRequestView.as_view(), name="spr_edit"),
    path("requests/<int:request_id>/request_payment/", request.RequestPaymentView.as_view(), name="spr_payment"),
    path("requests/<int:request_id>/review/", review.ReviewServiceRequestView.as_view(), name="spr_review"),
    path("inbox_review/", review.ServicePurchaseReviewInboxView.as_view(), name="review_inbox"),
    path("global_history/", review.global_history, name="global_history"),
    path("my_requests/", request.UnitServiceRequestsView.as_view(), name="my_service_requests"),


]
