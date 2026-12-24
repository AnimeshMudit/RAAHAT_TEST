import os
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from postgrest.exceptions import APIError
from pydantic import BaseModel, StringConstraints

from app.core import auth, brain, helplines
from app.core.memory import PatientHistory
from app.core.safety import is_crisis

# Change this whenever the consent wording changes: everyone is then asked again.
CONSENT_VERSION = "2026-12-24"
STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "static")
PATIENT_FIELDS = "id,display_name,user_id,invite_expires_at,consent_version,consent_at,created_at"

# Errors raised on purpose by the database functions -> (status, code sent to the browser)
DB_ERRORS = {
    "email_not_confirmed": 403, "not_a_doctor": 403, "not_a_patient": 403,
    "already_linked": 409, "invalid_invite": 400, "not_linked": 409,
}

app = FastAPI(title="RAAHAT")


def text(max_length: int, min_length: int = 1):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=min_length, max_length=max_length)]


class ChatRequest(BaseModel):
    message: text(2000)


class InviteRequest(BaseModel):
    display_name: text(100)


class AcceptInviteRequest(BaseModel):
    code: text(40)


class EmergencyContact(BaseModel):
    name: text(100)
    phone: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?[0-9][0-9 -]{5,18}$")]


class ConsentRequest(BaseModel):
    version: text(40)
    emergency_contact: EmergencyContact | None = None


# Sign-in and roles -----------------------------------------------------------------------------

def get_session(authorization: Annotated[str | None, Header()] = None):
    try:
        return auth.open_session(authorization)
    except auth.NotSignedIn:
        raise HTTPException(401, "not_signed_in") from None
    except auth.ServiceDown:
        raise HTTPException(503, "service_unavailable") from None


Session = Annotated[auth.Session, Depends(get_session)]


def run(query):
    """Run a database query and turn failures into safe error codes."""
    try:
        return query.execute().data
    except APIError as e:
        if e.message in DB_ERRORS:
            raise HTTPException(DB_ERRORS[e.message], e.message) from None
        brain.log_failure(f"Database request ({e.code})", e)
    except Exception as e:
        brain.log_failure("Database request", e)
    raise HTTPException(503, "service_unavailable")


def own_patient(session: auth.Session) -> dict | None:
    rows = run(session.db.from_("patients").select(PATIENT_FIELDS + ",doctor_id").eq("user_id", session.user_id))
    return rows[0] if rows else None


def has_consent(patient: dict) -> bool:
    return bool(patient["consent_at"]) and patient["consent_version"] == CONSENT_VERSION


def require_patient(session: Session) -> PatientHistory:
    patient = own_patient(session)
    if not patient:
        raise HTTPException(403, "not_linked")
    if not has_consent(patient):
        raise HTTPException(403, "consent_required")
    return PatientHistory(session.db, patient["id"])


def require_doctor(session: Session) -> auth.Session:
    rows = run(session.db.from_("profiles").select("role").eq("id", session.user_id))
    if not rows or rows[0]["role"] != "doctor":
        raise HTTPException(403, "not_a_doctor")
    return session


Patient = Annotated[PatientHistory, Depends(require_patient)]
Doctor = Annotated[auth.Session, Depends(require_doctor)]


# Public ----------------------------------------------------------------------------------------

@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/helplines")
def get_helplines():
    return {"helplines": helplines.HELPLINES, "emergency": helplines.EMERGENCY_NUMBER}


@app.get("/api/config")
def get_config():
    return {"supabase_url": auth.supabase_url(), "supabase_anon_key": auth.public_key(),
            "consent_version": CONSENT_VERSION}


# Everyone signed in ----------------------------------------------------------------------------

@app.get("/api/me")
def get_me(session: Session):
    profile = run(session.db.rpc("ensure_profile", {}))
    profile = profile[0] if isinstance(profile, list) else profile
    me = {"id": profile["id"], "role": profile["role"], "full_name": profile["full_name"], "patient": None}
    if profile["role"] == "patient" and (patient := own_patient(session)):
        doctor = run(session.db.from_("profiles").select("full_name").eq("id", patient["doctor_id"]))
        me["patient"] = {"id": patient["id"], "display_name": patient["display_name"],
                         "doctor_name": doctor[0]["full_name"] if doctor else "",
                         "has_consent": has_consent(patient)}
    return me


# Patients --------------------------------------------------------------------------------------

@app.post("/api/invites/accept")
def accept_invite(req: AcceptInviteRequest, session: Session):
    return {"patient_id": run(session.db.rpc("accept_invite", {"p_code": req.code}))}


@app.post("/api/consent")
def give_consent(req: ConsentRequest, session: Session):
    if req.version != CONSENT_VERSION:
        raise HTTPException(409, "consent_text_outdated")
    run(session.db.rpc("give_consent", {"p_version": req.version}))
    if req.emergency_contact:
        patient = own_patient(session)
        run(session.db.from_("emergency_contacts").upsert(
            {"patient_id": patient["id"], **req.emergency_contact.model_dump()}, returning="minimal"))
    return {"status": "saved"}


@app.get("/api/history")
def get_history(patient: Patient):
    return {"messages": load_messages(patient, 100)}


@app.delete("/api/history")
def delete_history(patient: Patient):
    try:
        patient.clear()
    except Exception as e:
        brain.log_failure("Clearing history", e)
        raise HTTPException(503, "service_unavailable") from None
    return {"status": "cleared"}


@app.post("/api/chat")
def chat(req: ChatRequest, authorization: Annotated[str | None, Header()] = None):
    """Checks for a crisis before checking the login, so a login problem never hides the helplines."""
    try:
        result = brain.chat(require_patient(get_session(authorization)), req.message)
    except HTTPException:
        if not is_crisis(req.message):
            raise
        result = {"response": helplines.CRISIS_CARD, "is_crisis": True}
    return {"response": result["response"], "is_crisis": result["is_crisis"]}


# Doctors ---------------------------------------------------------------------------------------

def load_messages(history: PatientHistory, limit: int, before: int | None = None) -> list[dict]:
    try:
        return history.fetch(limit, before)
    except Exception as e:
        brain.log_failure("Loading history", e)
        raise HTTPException(503, "service_unavailable") from None


def describe(patient: dict) -> dict:
    status = "invited" if not patient["user_id"] else "active" if has_consent(patient) else "awaiting_consent"
    return {"id": patient["id"], "display_name": patient["display_name"], "status": status,
            "invite_expires_at": patient["invite_expires_at"], "created_at": patient["created_at"]}


def doctors_patient(session: auth.Session, patient_id: UUID) -> dict:
    rows = run(session.db.from_("patients").select(PATIENT_FIELDS)
               .eq("id", str(patient_id)).eq("doctor_id", session.user_id))
    if not rows:
        raise HTTPException(404, "patient_not_found")
    return rows[0]


@app.get("/api/doctor/patients")
def list_patients(session: Doctor):
    rows = run(session.db.from_("patients").select(PATIENT_FIELDS)
               .eq("doctor_id", session.user_id).order("created_at"))
    return {"patients": [describe(p) for p in rows]}


@app.post("/api/doctor/patients", status_code=201)
def invite_patient(req: InviteRequest, session: Doctor):
    return run(session.db.rpc("create_invite", {"p_display_name": req.display_name}))[0]


@app.get("/api/doctor/patients/{patient_id}")
def get_patient(patient_id: UUID, session: Doctor):
    patient = describe(doctors_patient(session, patient_id))
    contact = run(session.db.from_("emergency_contacts").select("name,phone").eq("patient_id", str(patient_id)))
    return {**patient, "emergency_contact": contact[0] if contact else None}


@app.delete("/api/doctor/patients/{patient_id}")
def cancel_invite(patient_id: UUID, session: Doctor):
    if doctors_patient(session, patient_id)["user_id"]:
        raise HTTPException(409, "invite_already_used")
    run(session.db.from_("patients").delete(returning="minimal").eq("id", str(patient_id)))
    return {"status": "cancelled"}


@app.get("/api/doctor/patients/{patient_id}/messages")
def get_patient_messages(patient_id: UUID, session: Doctor,
                         limit: Annotated[int, Query(ge=1, le=100)] = 50,
                         before: Annotated[int | None, Query(ge=1)] = None):
    doctors_patient(session, patient_id)
    return {"messages": load_messages(PatientHistory(session.db, str(patient_id)), limit, before)}


# Website ---------------------------------------------------------------------------------------

if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/")
    def index():
        return FileResponse(os.path.join(STATIC_DIR, "index.html"))
