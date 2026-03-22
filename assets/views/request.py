from django.forms import ValidationError
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from django.contrib.auth.decorators import login_required

from assets.queries import get_asset_request_logs, get_request_by_id, get_unit_asset_requests_queryset
from assets.services import accept_line, create_asset_request, reject_line, update_asset_request, check_all_lines_reviewed
from assets.validations import is_active_unit_ar_unit
from core.services import get_active_executing_unit
from core.utils import parse_date_range
from core.permissions import user_is_finances
from assets.forms import AnnualAssetForm
from assets.models import AssetRequest, AssetRequestLine


@login_required
def under_construction(request):
    """Vista genérica para evitar caídas durante la implementación."""
    return render(request, "shared/under_construction.html", {
        "message": "Esta funcionalidad de Activos está siendo habilitada por el equipo técnico."
    })


@login_required
def annual_asset_create(request):
    try:
        active_unit = get_active_executing_unit(request)
    except ValidationError:
        return redirect("select_unit")

    if not user_is_finances(request.user, active_unit):
        return HttpResponseForbidden("No autorizado.")

    next_url = (request.GET.get("next") or request.POST.get("next") or "").strip() or None
    initial_year = request.GET.get("year")

    if request.method == "POST":
        form = AnnualAssetForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect(next_url or "asset_purchases:review_inbox")
    else:
        initial = {}
        if initial_year:
            try:
                initial["year"] = int(initial_year)
            except ValueError:
                pass
        form = AnnualAssetForm(initial=initial)

    return render(request, "assets/annual_asset/create.html", {
        "form": form,
        "next": next_url or "",
    })



def new_asset_request(request):
    
    try:
        unit = get_active_executing_unit(request)
    except ValidationError:
        return redirect("core:select_unit")
    
    if request.method == "POST":
        description = request.POST.get("description", "").strip()
        justification = request.POST.get("justification", "").strip() or None
        asset_request = create_asset_request(
            unit=unit, 
            description=description, 
            user=request.user,
            justification=justification,
            )
        return redirect("home")

    return render(request, "assets/request/new_asset_request.html", {"active_unit": unit})





@login_required
def unit_requests(request):
    """Panel de 'Mis Activos' con filtros avanzados para la unidad activa."""
    # 1. Obtener la unidad activa de forma segura
    try:
        unit = get_active_executing_unit(request)
    except ValidationError:
        return redirect("core:select_unit")

    # 2. Capturar parámetros de filtrado desde el GET
    status_filter = (request.GET.get("status") or "").strip().lower()
    search_query = request.GET.get("q", "").strip()

    # Rangos de fechas usando tus utilidades core
    start_created = request.GET.get("start_created")
    end_created = request.GET.get("end_created")
    start_updated = request.GET.get("start_updated")
    end_updated = request.GET.get("end_updated")

    created_range = parse_date_range(start_created, end_created)
    updated_range = parse_date_range(start_updated, end_updated)

    # 3. Validaciones preventivas para el usuario
    if (start_created or end_created) and not created_range:
        messages.warning(request, "Rango de creación inválido.")
    
    if (start_updated or end_updated) and not updated_range:
        messages.warning(request, "Rango de actualización inválido.")

    # 4. Obtener el QuerySet filtrado
    # Nota: Asegúrate de que tu función en queries.py acepte estos argumentos (o usa **kwargs)
    assets_requests = get_unit_asset_requests_queryset(
        executing_unit_id=unit.id,
        statuses=[status_filter.upper()] if status_filter else None,
        search=search_query,
        created_range=created_range,
        updated_range=updated_range,
    )

    # 5. Contexto para el template
    ctx = {
        "unit": unit,
        "assets_requests": assets_requests,
        "status_filter": status_filter,
        "q": search_query,
        "start_created": start_created,
        "end_created": end_created,
        "start_updated": start_updated,
        "end_updated": end_updated,
    }
    
    return render(request, "assets/request/unit_requests.html", ctx)




def request_detail(request, request_id):
    unit = get_active_executing_unit(request)

    ar = get_request_by_id(request_id)  # o get_object_or_404(AssetRequest, pk=request_id)

    if not is_active_unit_ar_unit(ar_id=request_id, active_unit_id=unit.id):
        return HttpResponseForbidden("Acceso denegado.")

    lines = []
    can_review_lines = False

    if ar.status == AssetRequest.PROPOSAL_SENT_TO_UNIT:
        # Solo mostramos líneas una vez está “Proposal sent to unit”
        lines = (
            AssetRequestLine.objects
            .filter(request_id=ar.id)
            .order_by("id")
        )
        can_review_lines = True  # podrías además revisar rol/permisos aquí

    ctx = {
        "asset_request": ar,
        "logs": get_asset_request_logs(request_id),
        "unit": unit,
        "lines": lines,
        "can_review_lines": can_review_lines,
    }

    return render(request, "assets/request/request_details.html", ctx)

    

def edit_asset_request(request, request_id):
    unit = get_active_executing_unit(request)

    if not is_active_unit_ar_unit(ar_id=request_id, active_unit_id=unit.id):
        return HttpResponseForbidden("Acceso denegado.")
    
    ar = get_request_by_id(request_id)
    error = None

    if request.method == "POST":
        description = request.POST.get("description", "").strip()
        justification = request.POST.get("justification", "").strip() or None

        try:
            ar = update_asset_request(
                ar_id=request_id,
                description=description,
                justification=justification,
                user =request.user,
            )
            return redirect("asset_purchases:request_detail", request_id=request_id)
        except ValidationError as exc:
            error = str(exc)

    ctx = {
        "asset_request": ar,
        "error": error,
        "unit": unit,
    }

    return render(request, "assets/request/edit_request.html", ctx)
    


def view_asset_line(request, line_id):
    line = get_object_or_404(AssetRequestLine, pk=line_id)
    unit = get_active_executing_unit(request)

    error = None

    if request.method == "POST":
        action = request.POST.get("action")

        try:
            if action == "accept_line":
                accept_line(line=line, user=request.user, executing_unit=unit)
                check_all_lines_reviewed(line.request)
                messages.success(request, "Línea aceptada correctamente.")
                return redirect("asset_purchases:request_detail", request_id=line.request_id)

            elif action == "reject_line":
                reject_line(line=line, user=request.user, executing_unit=unit)
                check_all_lines_reviewed(line.request)
                messages.success(request, "Línea rechazada correctamente.")
                return redirect("asset_purchases:request_detail", request_id=line.request_id)

            else:
                error = "Acción inválida."

        except (ValidationError, ValueError) as e:
            error = " ".join(e.messages) if hasattr(e, "messages") else str(e)

    # 👇 Si hubo error, simplemente volvemos a renderizar la misma página
    return render(
        request,
        "assets/request/line_detail.html",
        {
            "line": line,
            "unit": unit,
            "error": error,
        },
    )





        