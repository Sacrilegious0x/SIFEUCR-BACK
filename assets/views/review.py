

from django.forms import ValidationError
from django.http import HttpResponseForbidden, JsonResponse
from django.views import View
from assets.forms import AssetRequestLineFormSet
from assets.queries import get_annual_assets, get_global_asset_requests_queryset, get_request_by_id
from assets.models import AnnualAsset, AssetRequest, AssetRequestLine
from django.shortcuts import redirect, render
from django.core.exceptions import PermissionDenied
from assets.validations import get_review_permission
from assets.services import apply_review_action, get_review_mode, set_lines_final_cost, mark_asset_as_delivered
from audit.services import audit_log
from core.services import get_active_executing_unit
from core.utils import parse_decimal
from core.permissions import user_is_controller, user_is_finances
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.db.models import Sum, F, ExpressionWrapper, DecimalField, Q
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.urls import reverse
from django.urls import NoReverseMatch
from django.shortcuts import get_object_or_404



def inbox(request):

    user = request.user
    active_unit = get_active_executing_unit(request)

    qs = AssetRequest.objects.none()
    annual_assets = AnnualAsset.objects.none()

    if user_is_finances(user, active_unit):
        qs = get_global_asset_requests_queryset(
            statuses=[AssetRequest.UNDER_SF_REVIEW],
        )

        annual_assets = get_annual_assets().annotate(
            requested_quantity=Coalesce(
                Sum(
                    "request_lines__quantity",
                    filter=Q(request_lines__status=AssetRequestLine.IN_PROCUREMENT)
                ),
                0,
            )
        )
    elif user_is_controller(user, active_unit):
        qs = get_global_asset_requests_queryset(
            statuses=[AssetRequest.UNDER_COES_REVIEW],
        )
    else:
        raise PermissionDenied("No tiene permiso para acceder a la bandeja de revisión.")

    context = {
        "asset_requests": qs,
        "annual_assets": annual_assets,
    }

    return render(request, "assets/review/inbox.html", context)



class AssetRequestReview(View):
    """
    Mismo endpoint para COES y Finanzas.
    - COES: usa apply_review_action (aprobar/rechazar/etc.)
    - Finanzas: edita líneas + guardar borrador + finalizar propuesta
    """

    template_coes = "assets/review/review_request.html"
    template_finances = "assets/review/finances_review.html"

    def get(self, request, request_id):
        
        active_unit = get_active_executing_unit(request)
        ar = get_object_or_404(AssetRequest, pk=request_id)

        review_mode = get_review_mode(user=request.user, ar=ar, active_unit=active_unit)

        if review_mode == "finances":
            formset = AssetRequestLineFormSet(instance=ar)
            return render(request, self.template_finances, {
                "asset_request": ar,
                "formset": formset,
                "create_asset_url": self._create_asset_url(ar),
                "mode": "FINANCES",
            })


        # COES mode

        return render(request, self.template_coes, {
            "asset_request": ar,
            "error": None,
            "mode": "COES",
        })


    def post(self, request, request_id):
        ar = get_object_or_404(AssetRequest, pk=request_id)
        active_unit = get_active_executing_unit(request)
        review_mode = get_review_mode(user=request.user, ar=ar, active_unit=active_unit)
        if review_mode == "finances":
            return self._post_finances(request, ar)
        return self._post_coes(request, ar)

    # ---------- FINANCES ----------

    def _post_finances(self, request, ar):
        # asegura estado correcto
        if ar.status != AssetRequest.UNDER_SF_REVIEW:
            return HttpResponseForbidden("No se puede editar en este estado.")

        formset = AssetRequestLineFormSet(request.POST, instance=ar)
        action = request.POST.get("action", "save_draft").strip()

        if not formset.is_valid():
            total = self._compute_total_from_annual_assets(ar)
            return render(request, self.template_finances, {
                "asset_request": ar,
                "formset": formset,
                "total": total,
                "create_asset_url": self._create_asset_url(ar),
                "mode": "FINANCES",
            })

        formset.save()

        if action == "finalize":
            # al menos una línea
            if ar.lines.count() == 0:
                messages.error(request, "Debés agregar al menos una línea antes de finalizar.")
                return redirect("asset_purchases:review_request", request_id=ar.pk)

            ar.status = AssetRequest.PROPOSAL_SENT_TO_UNIT
            ar.save(update_fields=[
                "status",
            ])

            audit_log(
                target=ar,
                action="finalize",
                note=f"Revisión de Finanzas finalizada. Enviada a la unidad para valoración.",
                actor=request.user,
            )

            messages.success(request, "Propuesta enviada a la unidad. Queda pendiente de reservas.")
            return redirect("asset_purchases:review_inbox")  # o inbox finanzas

        messages.success(request, "Borrador guardado.")
        return redirect("asset_purchases:review_request", request_id=ar.pk)

    # ---------- COES ----------

    def _post_coes(self, request, ar):
        active_unit = get_active_executing_unit(request)
        permission = get_review_permission(user=request.user, active_unit=active_unit)

        action = request.POST.get("action", "").strip()
        error = None

        try:
            redirect_to_inbox, error = apply_review_action(
                ar=ar,
                user=request.user,
                permission=permission,
                action=action,
                reviewer_note=request.POST.get("reviewer_note", ""),
            )
            if redirect_to_inbox:
                return redirect("asset_purchases:review_inbox")

        except Exception as exc:
            error = str(exc)

        return render(request, self.template_coes, {
            "asset_request": ar,
            "error": error,
            "permission": permission,
            "mode": "COES",
        })

    # ---------- HELPERS ----------


    def _create_asset_url(self, ar):
        year = getattr(ar, "year", None) or timezone.now().year
        try:
            base = reverse("asset_purchases:annual_asset_create")
        except NoReverseMatch:
            return ""

        next_url = reverse("asset_purchases:review_request", kwargs={"request_id": ar.pk})
        return base + f"?year={year}&next=" + next_url

    def _compute_total_from_annual_assets(self, ar):
        total = 0
        for line in ar.lines.select_related("annual_asset").all():
            unit_cost = getattr(getattr(line, "annual_asset", None), "estimated_unit_price", 0) or 0
            total += (line.quantity or 0) * unit_cost
        return total




def annual_asset_details(request, pk):
    asset = get_object_or_404(AnnualAsset, pk=pk)

    per_unit = (
        AssetRequestLine.objects
        .filter(annual_asset=asset)
        .values(
            unit_id=F("request__unit__id"),
            unit_name=F("request__unit__name"),
        )
        .annotate(
            total_units=Coalesce(Sum("quantity"), 0)
        )
        .order_by("-total_units")
    )

    if request.method == "POST":
        action = request.POST.get("action", "").strip()
        if action == "mark_delivered":
            # mark_asset_as_delivered(asset=asset, user=request.user)
            pass

    context = {
        "annual_asset": asset,
        "per_unit": per_unit,
    }

    return render(request, "assets/annual_asset/details.html", context)




def set_final_unit_price(request, pk):
    # vista para asignar precio final a AnnualAsset (solo para finanzas)
    active_unit = get_active_executing_unit(request)
    if not user_is_finances(request.user, active_unit):
        return HttpResponseForbidden("No autorizado.")

    annual_asset = get_object_or_404(AnnualAsset, pk=pk)

    if request.method == "POST":
        price_str = request.POST.get("final_unit_price", "").strip()
        error = None
        try:
            price = parse_decimal(price_str)
            if price < 0:
                raise ValueError("El precio no puede ser negativo.")
        except Exception:
            messages.error(request, "Precio inválido. Ingresá un número válido.")
            return redirect("asset_purchases:annual_asset_details", pk=pk)

        annual_asset.final_unit_price = price
        annual_asset.save(update_fields=["final_unit_price"])
        messages.success(request, "Precio actualizado exitosamente.")

        set_lines_final_cost(
            annual_asset=annual_asset,
            final_unit_price=price,
        )

        return redirect("asset_purchases:annual_asset_details", pk=pk)

    # 👇 IMPORTANTE: renderizar el HTML del formulario
    return render(
        request,
        "assets/annual_asset/set_final_price.html",
        {
            "annual_asset": annual_asset,
        },
    )










def review_request(request, request_id):

    active_unit = get_active_executing_unit(request)

    try:
        permission = get_review_permission(user = request.user, active_unit=active_unit)
    except ValidationError as exc:
        raise PermissionDenied(str(exc)) from exc
    
    
    ar =  get_request_by_id(request_id)
    error = None


    if request.method == "POST":
        action = request.POST.get("action", "").strip()

        try:
            redirect_to_inbox, error = apply_review_action(
                ar=ar,
                user=request.user,
                permission=permission,
                action=action,
                reviewer_note=request.POST.get("reviewer_note", ""),
            )
            if redirect_to_inbox:
                return redirect("asset_purchases:review_inbox")

        except Exception as exc:
            error = str(exc)

    context = {
        "asset_request": ar,
        "error": error,
        "permission": permission,

    }

    return render(request, "assets/review/review_request.html", context)




class FinancesAssetRequestReviewView(LoginRequiredMixin, View):
    """
    Nota: uso una vista tipo function-like con render porque es más cómodo para POST + formset.
    Si querés, la pasamos luego a UpdateView.
    """
    template_name = "assets/review_finances/review.html"

    def dispatch(self, request, *args, **kwargs):
        try:
            active_unit = get_active_executing_unit(request)
        except ValidationError:
            return redirect("select_unit")

        if not user_is_finances(request.user, active_unit):
            return HttpResponseForbidden("No autorizado.")
        return super().dispatch(request, *args, **kwargs)


    def get(self, request, pk):
        asset_request = get_object_or_404(AssetRequest, pk=pk)

        # opcional: permitir solo cuando está en el estado correcto
        if asset_request.status != AssetRequest.Status.UNDER_FINANCES_REVIEW:
            messages.warning(request, "Esta solicitud no está en revisión de Finanzas.")
            return redirect("asset_purchases:review_inbox")

        formset = AssetRequestLineFormSet(instance=asset_request)

        total = self._compute_total(asset_request)

        context = {
            "asset_request": asset_request,
            "formset": formset,
            "total": total,
            "create_asset_url": self._create_asset_url(asset_request),
        }
        return render(request, self.template_name, context)


    def post(self, request, pk):
        asset_request = get_object_or_404(AssetRequest, pk=pk)

        if asset_request.status != AssetRequest.UNDER_SF_REVIEW:
            return HttpResponseForbidden("No se puede editar en este estado.")

        formset = AssetRequestLineFormSet(request.POST, instance=asset_request)
        action = request.POST.get("action", "save_draft")


        if not formset.is_valid():
            total = self._compute_total(asset_request)
            return render(request, self.template_name, {
                "asset_request": asset_request,
                "formset": formset,
                "total": total,
                "create_asset_url": self._create_asset_url(asset_request),
            })
        

        # Guarda líneas (incluye deletes)
        formset.save()


        if action == "finalize":
            # validación extra: debe haber al menos 1 línea no borrada
            if asset_request.lines.count() == 0:
                messages.error(request, "Debés agregar al menos una línea antes de finalizar.")
                return redirect("finances_asset_review", pk=asset_request.pk)

            asset_request.status = AssetRequest.Status.PENDING_UNIT_RESERVATION
            asset_request.finances_review_completed_at = timezone.now()
            asset_request.finances_review_completed_by = request.user
            asset_request.save(update_fields=[
                "status",
                "finances_review_completed_at",
                "finances_review_completed_by",
            ])

            audit_log(
                target=asset_request,
                action="finalize",
                note=f"Revisión de Finanzas finalizada. Enviada a la unidad para valoración.",
                actor=request.user,
            )

            messages.success(request, "Propuesta enviada a la unidad. Queda pendiente de reservas.")
            return redirect("finances_asset_inbox")

        messages.success(request, "Borrador guardado.")
        return redirect("finances_asset_review", pk=asset_request.pk)


    def _compute_total(self, asset_request):
        # total = Σ(quantity * unit_cost)
        return asset_request.lines.aggregate(
            total=Sum(
                ExpressionWrapper(
                    F("quantity") * F("unit_cost"),
                    output_field=DecimalField(max_digits=14, decimal_places=2),
                )
            )
        )["total"] or 0

    def _create_asset_url(self, asset_request):
        # si tenés year asociado al budget, mejor usar ese
        year = getattr(asset_request, "year", None) or timezone.now().year
        return reverse("annual_asset_create") + f"?year={year}&next=" + reverse("finances_asset_review", kwargs={"pk": asset_request.pk})



class AnnualAssetDetailJson(View):
    def get(self, request, pk):
        # si querés restringirlo a finanzas
        active_unit = get_active_executing_unit(request)
        if not user_is_finances(request.user, active_unit):
            return HttpResponseForbidden("No autorizado.")

        a = get_object_or_404(AnnualAsset, pk=pk)
        return JsonResponse({
            "id": a.pk,
            "name": a.name,
            "description": a.description or "",
            "estimated_unit_price": str(getattr(a, "estimated_unit_price", "")),
            "year": getattr(a, "year", ""),
        })