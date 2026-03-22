import requests
from requests import exceptions as req_exc

HACIENDA_AE_URL = "https://api.hacienda.go.cr/fe/ae"


class HaciendaError(Exception):
    def __init__(self, message: str, *, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code

def fetch_hacienda_payload(id_number: str) -> dict:
    if id_number is None:
        raise HaciendaError("Identificación requerida.")

    id_number = str(id_number).strip()
    if not id_number:
        raise HaciendaError("Identificación requerida.")

    try:
        r = requests.get(HACIENDA_AE_URL, params={"identificacion": id_number}, timeout=10)
    except (req_exc.Timeout, req_exc.ConnectionError) as e:
        raise HaciendaError(f"No se pudo conectar con Hacienda: {e.__class__.__name__}.")
    except req_exc.RequestException as e:
        raise HaciendaError(f"Error consultando Hacienda: {e.__class__.__name__}.")

    if r.status_code >= 400:
        detail = None
        try:
            payload = r.json()
            detail = payload.get("mensaje") or payload.get("message") or payload.get("error")
        except Exception:
            payload = None

        if not detail:
            detail = (r.text or "").strip() or "Bad Request"

        # Avoid huge HTML responses.
        if len(detail) > 400:
            detail = detail[:400] + "…"

        raise HaciendaError(f"Hacienda respondió {r.status_code}: {detail}", status_code=r.status_code)

    try:
        return r.json()
    except Exception:
        raise HaciendaError("Respuesta inválida de Hacienda.", status_code=r.status_code)


def hacienda_allows_purchase(payload: dict) -> tuple[bool, str]:
    situacion = payload.get("situacion") or {}
    moroso = (situacion.get("moroso") or "").strip().upper()
    omiso = (situacion.get("omiso") or "").strip().upper()
    estado = (situacion.get("estado") or "").strip()

    # reglas
    if moroso != "NO":
        return (False, "Hacienda indica MOROSO.")
    if omiso != "NO":
        return (False, "Hacienda indica OMISO.")
    estado_norm = " ".join(estado.split()).lower()
    if estado_norm and estado_norm not in ("inscrito", "inscrito de oficio"):
        # opcional: si querés ser estricto
        return (False, f"Hacienda indica estado: '{estado}'.")
    return (True, "Hacienda OK (NO moroso, NO omiso).")


def hacienda_situation_summary(payload: dict | str) -> dict[str, str]:
    if isinstance(payload, str):
        payload = fetch_hacienda_payload(payload)

    situation = payload.get("situacion") or {}
    moroso = (situation.get("moroso") or "").strip().upper() or "—"
    omiso = (situation.get("omiso") or "").strip().upper() or "—"
    estado = (situation.get("estado") or "").strip() or "—"

    regimen = payload.get("regimen") or {}
    descripcion_regimen = (regimen.get("descripcion") or "").strip() or "—"
    return {
        "estado": estado,
        "moroso": moroso,
        "omiso": omiso,
        "descripcion_regimen": descripcion_regimen,
    }