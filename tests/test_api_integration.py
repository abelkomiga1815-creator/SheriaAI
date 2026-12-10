"""End-to-end test against a real PostgreSQL + pgvector. Set TEST_DATABASE_URL to run, for example:

    TEST_DATABASE_URL=postgresql+psycopg://sheria_user:<password>@localhost:5432/sheria_test pytest tests/test_api_integration.py

WARNING: the target database is wiped.
"""
import os

import pytest

pytestmark = pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL not set")

CONST_1977 = """
Article 1
The United Republic of Tanzania is one state and a sovereign united republic.
Article 2
The territory of the United Republic consists of the whole of the mainland and Zanzibar islands.
Article 3
The United Republic is a democratic state which adheres to multi-party democracy and the rule of law.
Article 4
State authority in the United Republic shall be exercised by two organs, the executive and the judiciary.
Article 5
Every citizen of the United Republic who has attained eighteen years has the right to vote in elections.
""" * 2

CONST_2014 = """
Article 1
The Proposed Constitution describes a three government structure with a Tanganyika government.
Article 2
The proposed structure of government includes a federal government and Zanzibar government.
Article 3
The proposed text provides that the President is elected by a majority of votes cast.
Article 4
The proposed text provides for a reduced number of members of the National Assembly.
Article 5
The proposed constitution states that every person has a right to life and dignity.
"""


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    from sqlalchemy import text

    import app.models  # noqa: F401
    from app.core.database import Base, SessionLocal, engine
    from app.core.security import hash_password
    from app.models.user import User

    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = SessionLocal()
    db.add(User(email="admin@test.tz", password_hash=hash_password("AdminPass123"), role="admin"))
    db.commit()
    db.close()

    from app.main import app

    with TestClient(app) as c:
        yield c


def _login(client, email, password):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _upload(client, headers, text, title, year, status):
    r = client.post(
        "/api/admin/documents",
        headers=headers,
        files={"file": (f"{year}.txt", text.encode(), "text/plain")},
        data={
            "title": title, "year": year, "status": status, "document_type": "CONSTITUTION",
            "jurisdiction": "TANZANIA", "language": "EN", "domain": "constitutional",
            "source_authority": "Test authority", "version_label": "v1", "publish": "true",
        },
    )
    assert r.status_code == 202, r.text
    return r.json()


def test_full_flow(client):
    admin = _login(client, "admin@test.tz", "AdminPass123")
    _upload(client, admin, CONST_1977, "Constitution of the United Republic of Tanzania", 1977, "CURRENT")
    _upload(client, admin, CONST_2014, "Proposed Constitution of the United Republic of Tanzania", 2014, "PROPOSED")

    jobs = client.get("/api/admin/ingestion-jobs", headers=admin).json()
    assert all(j["status"] == "completed" for j in jobs), jobs

    # unauthorised users cannot use admin routes
    reg = client.post("/api/auth/register", json={"email": "user@test.tz", "password": "UserPass1234", "language": "en"})
    assert reg.status_code == 201
    user = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    assert client.get("/api/admin/documents", headers=user).status_code == 403
    assert client.get("/api/admin/documents").status_code == 401

    # ordinary question -> current law only
    r = client.post("/api/chat", headers=user, json={"message": "What does the constitution say about the right to vote at eighteen years?"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["mode"] == "current"
    assert body["sources"], body
    assert all(s["status"] == "CURRENT" for s in body["sources"])
    assert all(s["year"] == 1977 for s in body["sources"])

    # explicit proposal question -> proposed documents, flagged as proposal
    r = client.post("/api/chat", headers=user, json={"message": "What does the Proposed Constitution 2014 say about the structure of government?"})
    body = r.json()
    assert body["mode"] == "proposed"
    assert body["sources"] and all(s["status"] == "PROPOSED" for s in body["sources"])

    # comparison uses both documents and keeps their status separate
    r = client.post("/api/chat", headers=user, json={"message": "Compare the 1977 and 2014 constitution on the President and structure of government"})
    body = r.json()
    assert body["mode"] == "comparison"
    statuses = {s["status"] for s in body["sources"]}
    assert statuses <= {"CURRENT", "PROPOSED"}

    # citation traces back to a real provision
    pid = body["sources"][0]["provision_id"]
    s = client.get(f"/api/sources/{pid}", headers=user)
    assert s.status_code == 200 and s.json()["document"]["status"] in ("CURRENT", "PROPOSED")

    # feedback + history
    r = client.post("/api/feedback", headers=user, json={"message_id": body["message_id"], "rating": 1})
    assert r.status_code == 201
    convs = client.get("/api/conversations", headers=user).json()
    assert convs


def test_new_version_keeps_old_version(client):
    admin = _login(client, "admin@test.tz", "AdminPass123")
    docs = client.get("/api/admin/documents", headers=admin).json()
    d1977 = next(d for d in docs if d["year"] == 1977)
    r = client.post(
        f"/api/admin/documents/{d1977['id']}/versions",
        headers=admin,
        files={"file": ("v2.txt", CONST_1977.encode(), "text/plain")},
        data={"version_label": "v2", "publish": "true"},
    )
    assert r.status_code == 202
    docs = client.get("/api/admin/documents", headers=admin).json()
    d1977 = next(d for d in docs if d["year"] == 1977)
    statuses = {v["version_label"]: v["status"] for v in d1977["versions"]}
    assert statuses["v1"] == "SUPERSEDED" and statuses["v2"] == "CURRENT"
