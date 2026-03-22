# forms.py
from django import forms
from django.forms import inlineformset_factory
from decimal import Decimal

from .models import AnnualAsset, AssetRequest, AssetRequestLine




class AssetRequestLineForm(forms.ModelForm):
    class Meta:
        model = AssetRequestLine
        fields = ["annual_asset",  "quantity", ]

    def clean_quantity(self):
        q = self.cleaned_data.get("quantity") or 0
        if q <= 0:
            raise forms.ValidationError("La cantidad debe ser mayor a 0.")
        return q


AssetRequestLineFormSet = inlineformset_factory(
    parent_model=AssetRequest,
    model=AssetRequestLine,
    form=AssetRequestLineForm,
    extra=1,
    can_delete=True,
)


class AnnualAssetForm(forms.ModelForm):
    class Meta:
        model = AnnualAsset
        fields = [
            "year",
            "name",
            "description",
            "estimated_unit_price",
            "is_active",
        ]
