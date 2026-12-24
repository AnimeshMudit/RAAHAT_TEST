"""Real access rules, end to end: API -> PostgREST -> Postgres. Run with scripts/test_db.sh."""
import os
import time
from uuid import uuid4

import pytest

if not os.getenv("TEST_DATABASE_URL"):
    pytest.skip("needs scripts/test_db.sh", allow_module_level=True)

import httpx
import jwt
import psycopg
from fastapi.testclient import TestClient

from app.api.server import CONSENT_VERSION, app
from app.core import auth

REST = os.environ["TEST_POSTGREST_URL"]
SECRET = os.environ["TEST_JWT_SECRET"]
NOBODY = str(uuid4())


@pytest.fixture(scope="session")
def pg():
    with psycopg.connect(os.environ["TEST_DATABASE_URL"], autocommit=True) as conn:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            try:
                if httpx.get(f"{REST}/profiles", headers={"Authorization": f"Bearer {token(NOBODY)}"}).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(0.2)
        else:
            pytest.exit("PostgREST did not become ready", 1)
        yield conn


def token(user_id, role="authenticated"):
    return jwt.encode({"sub": user_id, "role": role, "exp": int(time.time()) + 600}, SECRET, "HS256")


class Person:
    def __init__(self, user_id):
        self.id = user_id
        self.headers = {"Authorization": f"Bearer {token(user_id)}"}
        self.api = TestClient(app, headers=self.headers)

    def rest(self, method, path, **kwargs):
        """Skip the API and talk to the database directly, as an attacker with the public key could."""
        headers = {**self.headers, "Prefer": "return=representation"}
        return httpx.request(method, f"{REST}/{path}", headers=headers, **kwargs)


@pytest.fixture
def people(pg, monkeypatch):
    monkeypatch.setattr(auth, "verify_token", lambda t: jwt.decode(t, SECRET, ["HS256"])["sub"])
    real_client = auth.SyncPostgrestClient
    monkeypatch.setattr(auth, "SyncPostgrestClient", lambda url, **kw: real_client(REST, **kw))
    pg.execute("truncate auth.users, private.doctor_emails cascade")

    def person(email, name, confirmed=True):
        user_id = str(uuid4())
        pg.execute("insert into auth.users values (%s, %s, case when %s then now() end, "
                   "jsonb_build_object('full_name', %s::text))", (user_id, email, confirmed, name))
        return Person(user_id)

    pg.execute("insert into private.doctor_emails values ('d1@example.com'), ('d2@example.com')")
    d1, d2 = person("D1@example.com", "Dr One"), person("d2@example.com", "Dr Two")
    p1, p2 = person("p1@example.com", "P One"), person("p2@example.com", "P Two")
    for who in (d1, d2, p1, p2):
        assert who.api.get("/api/me").status_code == 200
    p1.record, p2.record = link(d1, p1, "Patient One"), link(d2, p2, "Patient Two")
    p1.make, p1.pg = person, pg
    return d1, d2, p1, p2


def link(doctor, patient, name, consent=True):
    invite = doctor.api.post("/api/doctor/patients", json={"display_name": name})
    assert invite.status_code == 201, invite.text
    accepted = patient.api.post("/api/invites/accept", json={"code": invite.json()["invite_code"].lower()})
    assert accepted.json() == {"patient_id": invite.json()["patient_id"]}
    if consent:
        assert patient.api.post("/api/consent", json={
            "version": CONSENT_VERSION, "emergency_contact": {"name": f"Contact of {name}", "phone": "+91 98765 43210"},
        }).status_code == 200
    return accepted.json()["patient_id"]


def test_normal_use(people, mock_groq):
    d1, _, p1, _ = people
    me = p1.api.get("/api/me").json()
    assert me["role"] == "patient" and me["patient"]["doctor_name"] == "Dr One" and me["patient"]["has_consent"]
    assert d1.api.get("/api/me").json()["role"] == "doctor"

    assert p1.api.post("/api/chat", json={"message": "hello"}).json()["response"] == "mock reply"
    assert p1.api.post("/api/chat", json={"message": "I want to die"}).json()["is_crisis"]
    mine = p1.api.get("/api/history").json()["messages"]
    assert [(m["role"], m["is_crisis"]) for m in mine] == [
        ("user", False), ("assistant", False), ("user", True), ("assistant", True)]

    url = f"/api/doctor/patients/{p1.record}"
    assert d1.api.get(url).json()["emergency_contact"]["name"] == "Contact of Patient One"
    assert [p["status"] for p in d1.api.get("/api/doctor/patients").json()["patients"]] == ["active"]
    assert d1.api.get(url + "/messages").json()["messages"] == mine
    older = d1.api.get(url + f"/messages?before={mine[2]['id']}&limit=1").json()["messages"]
    assert older == [mine[1]]

    assert p1.api.delete("/api/history").status_code == 200
    assert p1.api.get("/api/history").json()["messages"] == []


def test_api_keeps_people_apart(people, mock_groq):
    d1, d2, p1, p2 = people
    p1.api.post("/api/chat", json={"message": "secret of one"})
    p2.api.post("/api/chat", json={"message": "secret of two"})
    assert "secret of one" not in p2.api.get("/api/history").text
    for path in ("", "/messages"):
        url = f"/api/doctor/patients/{p1.record}{path}"
        assert d2.api.get(url).status_code == 404
        assert p2.api.get(url).status_code == 403
        assert p1.api.get(url).status_code == 403
    assert p1.record not in d2.api.get("/api/doctor/patients").text
    assert d2.api.delete(f"/api/doctor/patients/{p1.record}").status_code == 404
    p2.api.delete("/api/history")
    assert "secret of one" in p1.api.get("/api/history").text
    for who in (d1, d2):
        assert who.api.get("/api/history").status_code == 403


def test_database_keeps_people_apart_without_the_api(people, mock_groq):
    d1, d2, p1, p2 = people
    p1.api.post("/api/chat", json={"message": "secret of one"})
    tables = ("chat_messages?patient_id", "emergency_contacts?patient_id", "patients?id")
    for outsider in (p2, d2, Person(NOBODY)):
        for table in tables:
            fields = "&select=id" if table.startswith("patients") else ""
            assert outsider.rest("GET", f"{table}=eq.{p1.record}{fields}").json() == []
        assert outsider.rest("GET", f"profiles?id=eq.{p1.id}").json() == []
        assert outsider.rest("DELETE", f"chat_messages?patient_id=eq.{p1.record}").json() == []
        forged = {"patient_id": p1.record, "role": "user", "content": "forged"}
        assert outsider.rest("POST", "chat_messages", json=forged).status_code == 403
        contact = {"patient_id": p1.record, "name": "x", "phone": "12345"}
        assert outsider.rest("POST", "emergency_contacts", json=contact).status_code == 403
        assert outsider.rest("PATCH", f"emergency_contacts?patient_id=eq.{p1.record}", json={"name": "x"}).json() == []
    # The right doctor can read but not write or delete.
    assert len(d1.rest("GET", f"chat_messages?patient_id=eq.{p1.record}").json()) == 2
    assert d1.rest("DELETE", f"chat_messages?patient_id=eq.{p1.record}").json() == []
    assert d1.rest("POST", "chat_messages", json=forged).status_code == 403
    assert len(p1.rest("GET", "chat_messages").json()) == 2


def test_nobody_can_promote_or_relink_themselves(people):
    d1, d2, p1, p2 = people
    for who in (p2, d2):
        assert who.rest("PATCH", f"profiles?id=eq.{who.id}", json={"role": "doctor"}).status_code == 403
        assert who.rest("PATCH", f"patients?id=eq.{p1.record}", json={"user_id": who.id}).status_code == 403
        assert who.rest("POST", "patients", json={"doctor_id": d2.id, "display_name": "x"}).status_code == 403
    assert d1.rest("GET", "patients?select=invite_hash").status_code == 403
    assert d1.rest("GET", "doctor_emails").status_code == 404
    assert p1.api.post("/api/doctor/patients", json={"display_name": "x"}).status_code == 403
    assert p1.rest("POST", "rpc/create_invite", json={"p_display_name": "x"}).json()["message"] == "not_a_doctor"
    # A doctor can't delete a patient who has joined.
    assert d1.api.delete(f"/api/doctor/patients/{p1.record}").status_code == 409
    assert d1.rest("DELETE", f"patients?id=eq.{p1.record}&select=id").json() == []


def test_public_key_alone_reads_nothing(people):
    anon = {"Authorization": f"Bearer {token(NOBODY, 'anon')}"}
    for table in ("profiles", "patients", "chat_messages", "emergency_contacts", "users", "messages"):
        for headers in (anon, {}, {"Authorization": f"Bearer {token(NOBODY)}"} if table in ("users", "messages") else anon):
            assert httpx.get(f"{REST}/{table}", headers=headers).status_code in (401, 403), table
    for function in ("ensure_profile", "accept_invite", "give_consent", "create_invite"):
        assert httpx.post(f"{REST}/rpc/{function}", headers=anon, json={}).status_code in (401, 403, 404)


def test_old_rows_are_locked_not_deleted(people):
    pg = people[2].pg
    assert pg.execute("select count(*) from public.users").fetchone() == (1,)
    assert pg.execute("select count(*) from public.messages").fetchone() == (1,)


def test_consent_comes_first(people, mock_groq):
    d1, _, p1, _ = people
    p3 = p1.make("p3@example.com", "P Three")
    p3.api.get("/api/me")
    assert p3.api.post("/api/chat", json={"message": "hello"}).json()["detail"] == "not_linked"
    record = link(d1, p3, "Patient Three", consent=False)
    assert p3.api.post("/api/chat", json={"message": "hello"}).json()["detail"] == "consent_required"
    assert p3.api.get("/api/history").status_code == 403
    message = {"patient_id": record, "role": "user", "content": "x"}
    assert p3.rest("POST", "chat_messages", json=message).status_code == 403
    assert p3.api.post("/api/chat", json={"message": "I want to die"}).json()["is_crisis"]
    assert p3.api.post("/api/consent", json={"version": "old"}).status_code == 409
    assert [p["status"] for p in d1.api.get("/api/doctor/patients").json()["patients"]] == ["active", "awaiting_consent"]


def test_invites(people):
    d1, d2, p1, p2 = people
    p3 = p1.make("p3@example.com", "P Three")
    p3.api.get("/api/me")
    accept = lambda who, code: who.api.post("/api/invites/accept", json={"code": code})
    invite = d1.api.post("/api/doctor/patients", json={"display_name": "New"}).json()
    assert accept(p3, "AAAA-BBBB-CCCC").json()["detail"] == "invalid_invite"
    assert accept(d2, invite["invite_code"]).json()["detail"] == "not_a_patient"
    assert accept(p2, invite["invite_code"]).json()["detail"] == "already_linked"
    p1.pg.execute("update public.patients set invite_expires_at = now() - interval '1 second' where id = %s",
                  (invite["patient_id"],))
    assert accept(p3, invite["invite_code"]).json()["detail"] == "invalid_invite"
    assert d1.api.delete(f"/api/doctor/patients/{invite['patient_id']}").status_code == 200

    second = d1.api.post("/api/doctor/patients", json={"display_name": "New"}).json()
    assert accept(p3, second["invite_code"]).status_code == 200
    p4 = p1.make("p4@example.com", "P Four")
    p4.api.get("/api/me")
    assert accept(p4, second["invite_code"]).json()["detail"] == "invalid_invite"


def test_unconfirmed_email_gets_no_role(people):
    fake = people[2].make("d1@example.com", "Impostor", confirmed=False)
    assert fake.api.get("/api/me").json()["detail"] == "email_not_confirmed"
    assert fake.api.get("/api/doctor/patients").status_code == 403
