from django.urls import path

from assets.views import review

from .views import request

from django.urls import path
from .views import request


app_name = "asset_purchases"

urlpatterns = [
    # Mismo nombre que en el template, pero apunta a la vista segura
    path("new/", request.new_asset_request, name="new_asset_request"),
    path("unit-requests/", request.unit_requests, name="unit_requests"),
    path("inventory/", request.under_construction, name="asset_inventory"),
    path("review_inbox/", review.inbox, name="review_inbox"),
    # path("review/<int:request_id>/", review.review_request, name="review_request"),
    path("review/<int:request_id>/", review.AssetRequestReview.as_view(), name="review_request"),
    path("request/<int:request_id>/", request.request_detail, name="request_detail"),
    path("request/<int:request_id>/edit/", request.edit_asset_request, name="edit_asset_request"),
    path("annual-assets/<int:pk>/json/", review.AnnualAssetDetailJson.as_view(), name="annual_asset_json"),
    # Annual asset catalog (used by Finanzas review)
    path("annual-assets/new/", request.annual_asset_create, name="annual_asset_create"),
    path("line/<int:line_id>/", request.view_asset_line, name="line_detail"),
    path("annual-assets/<int:pk>/", review.annual_asset_details, name="annual_asset_details"),
    path("annual-assets/<int:pk>/set-final-price/", review.set_final_unit_price, name="set_final_price"),
    
]