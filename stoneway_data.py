"""Stoneway data model, calculations and optional shared database for Streamlit."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from uuid import uuid4

PROJECT_STATUSES = ["Planning", "Scheduled", "In progress", "On hold", "Completed", "Cancelled"]
TASK_STATUSES = ["Planned", "In progress", "Done", "On hold"]
DOC_TYPES = ["Quote", "Contract", "Invoice"]
PAYMENT_METHODS = ["E-transfer", "Cash", "Cheque", "Bank transfer", "Card", "Other"]
CATEGORIES = ["Landscaping", "Hardscaping", "Interior renovation", "Exterior renovation", "Other"]
FILE_TYPES = {"image/jpeg", "image/png", "image/webp", "application/pdf"}
FILE_MAX = 3 * 1024 * 1024
WORKSPACE_MAX = 28 * 1024 * 1024


def uid():
    return uuid4().hex


def today(days=0):
    return (date.today() + timedelta(days=days)).isoformat()


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def decimal(value):
    try:
        d = Decimal(str(value or 0))
        if not d.is_finite():
            raise ValueError("Amounts must be finite.")
        return d
    except Exception as exc:
        raise ValueError("Invalid amount.") from exc


def cents(value):
    return decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def money(value):
    return f"${cents(value):,.2f}"


def calc(version):
    subtotal = sum((cents(decimal(i["qty"]) * decimal(i["price"])) for i in version["items"]), Decimal("0.00"))
    discount = min(subtotal, max(Decimal("0"), cents(version.get("discount"))))
    taxable = subtotal - discount
    tax = cents(taxable * decimal(version.get("tax")) / Decimal(100))
    return {k: float(v) for k, v in {"subtotal": subtotal, "discount": discount, "taxable": taxable, "hst": tax, "total": taxable + tax}.items()}


def latest(doc):
    return doc["versions"][-1]


def paid(doc):
    return float(sum((cents(p["amount"]) for p in doc.get("payments", [])), Decimal(0)))


def balance(doc):
    return float(cents(calc(latest(doc))["total"]) - cents(paid(doc)))


def doc_status(doc):
    if doc["type"] == "Invoice" and doc["status"] == "Issued":
        if balance(doc) <= 0:
            return "Paid"
        if latest(doc).get("due") and latest(doc)["due"] < today():
            return "Overdue"
        if paid(doc):
            return "Part paid"
        return "Unpaid"
    return doc["status"]


def active(project):
    return project["status"] not in {"Completed", "Cancelled"}


def blank():
    return {
        "schema": 1, "revision": 0, "counters": {"Quote": 130, "Contract": 90, "Invoice": 100},
        "company": {"name": "Stoneway Landscaping & Renovation", "phone": "613 890 1000",
                    "email": "info@stonewaylandscape.ca", "hst": "", "address": "",
                    "payment": "E-transfer / Cash / Cheque"},
        "projects": [], "docs": [], "events": [], "users": [],
    }


def next_number(state, kind):
    state["counters"][kind] += 1
    return f"{kind[0] if kind != 'Invoice' else 'I'}-{state['counters'][kind]:04d}"


def event(state, text):
    state["events"].insert(0, {"id": uid(), "text": text, "at": timestamp()})
    state["events"] = state["events"][:150]


def version_for(project, company):
    return {"title": project["name"], "client": project["client"], "address": project["address"],
            "email": project.get("email", ""), "phone": project.get("phone", ""),
            "date": today(), "completion": project.get("end", today(30)), "due": today(30),
            "items": [{"desc": "", "qty": 1.0, "price": 0.0}], "tax": 13.0, "discount": 0.0,
            "deposit": 0.0, "notes": "", "payment": company["payment"], "company": deepcopy(company),
            "reason": "Initial issue", "createdAt": timestamp()}


def project_by_id(state, project_id):
    return next((p for p in state["projects"] if p["id"] == project_id), None)


def doc_by_id(state, doc_id):
    return next((d for d in state["docs"] if d["id"] == doc_id), None)


def validate_version(v):
    if not str(v.get("title", "")).strip() or not str(v.get("client", "")).strip():
        raise ValueError("A project title and client name are required.")
    if not v.get("items"):
        raise ValueError("Add at least one line item.")
    for item in v["items"]:
        if not str(item.get("desc", "")).strip() or decimal(item["qty"]) <= 0 or decimal(item["price"]) < 0:
            raise ValueError("Every line item needs a description, positive quantity and non-negative price.")
    if not 0 <= decimal(v.get("tax")) <= 100:
        raise ValueError("HST must be between 0 and 100%.")
    p = calc(v)
    if not 0 <= decimal(v.get("discount")) <= decimal(p["subtotal"]):
        raise ValueError("Discount must not exceed subtotal.")
    if not 0 <= decimal(v.get("deposit")) <= decimal(p["total"]):
        raise ValueError("Deposit terms must not exceed the total.")
    if v.get("due") and v.get("date") and v["due"] < v["date"]:
        raise ValueError("Payment due date must not be before document date.")


def create_quote(state, project_id, v):
    if not project_by_id(state, project_id):
        raise ValueError("Select an existing project.")
    validate_version(v)
    v = deepcopy(v)
    v.update(reason="Initial issue", createdAt=timestamp(), company=deepcopy(state["company"]))
    doc = {"id": uid(), "number": next_number(state, "Quote"), "type": "Quote",
           "projectId": project_id, "status": "Draft", "versions": [v], "payments": [], "statusHistory": []}
    state["docs"].insert(0, doc)
    event(state, f"Created {doc['number']}")
    return doc["id"]


def revise(state, doc_id, v, reason):
    doc = doc_by_id(state, doc_id)
    if not doc:
        raise ValueError("Document not found.")
    if not reason.strip():
        raise ValueError("Enter a revision reason.")
    validate_version(v)
    if cents(paid(doc)) > cents(calc(v)["total"]):
        raise ValueError("A revised total cannot be less than payments already recorded.")
    v = deepcopy(v)
    v.update(reason=reason.strip(), createdAt=timestamp(), company=deepcopy(state["company"]))
    doc["versions"].append(v)
    doc["status"] = "Draft"
    event(state, f"{doc['number']} revision {len(doc['versions'])} saved")


TRANSITIONS = {"Quote": {"Draft": "Sent", "Sent": "Accepted"},
               "Contract": {"Draft": "Signed"}, "Invoice": {"Draft": "Issued"}}


def transition(state, doc_id, next_status):
    doc = doc_by_id(state, doc_id)
    if not doc or TRANSITIONS[doc["type"]].get(doc["status"]) != next_status:
        raise ValueError("Invalid status transition.")
    doc["status"] = next_status
    doc["statusHistory"].append({"revision": len(doc["versions"]), "status": next_status, "at": timestamp()})
    event(state, f"{doc['number']} marked {next_status.lower()}")


def convert(state, doc_id):
    source = doc_by_id(state, doc_id)
    if not source or (source["type"], source["status"]) not in {("Quote", "Accepted"), ("Contract", "Signed")}:
        raise ValueError("Source must be accepted or signed before conversion.")
    if any(d.get("sourceId") == doc_id for d in state["docs"]):
        raise ValueError("A linked document already exists.")
    kind = "Contract" if source["type"] == "Quote" else "Invoice"
    v = deepcopy(latest(source))
    v.update(date=today(), createdAt=timestamp(), reason=f"Converted from {source['number']} R{len(source['versions'])}")
    if kind == "Invoice":
        v["due"] = today(30)
    else:
        v["due"] = ""
    document = {"id": uid(), "type": kind, "number": next_number(state, kind), "projectId": source["projectId"],
                "sourceId": source["id"], "sourceNumber": source["number"], "sourceRevision": len(source["versions"]),
                "quoteNumber": source["number"] if source["type"] == "Quote" else source.get("quoteNumber", ""),
                "status": "Draft", "versions": [v], "payments": [], "statusHistory": []}
    state["docs"].insert(0, document)
    event(state, f"{document['number']} created from {source['number']}")
    return document["id"]


def record_payment(state, doc_id, amount, paid_on, method, reference):
    doc = doc_by_id(state, doc_id)
    amount = cents(amount)
    if not doc or doc["type"] != "Invoice" or doc["status"] != "Issued":
        raise ValueError("Payments can only be recorded against an issued invoice.")
    if not 0 < amount <= cents(balance(doc)):
        raise ValueError("Payment must be positive and cannot exceed the remaining balance.")
    date.fromisoformat(paid_on)
    doc["payments"].append({"id": uid(), "date": paid_on, "amount": float(amount), "method": method, "reference": reference, "createdAt": timestamp()})
    event(state, f"{money(amount)} payment on {doc['number']}")


def seed():
    s = blank()
    samples = [
        ("p-001", "Orleans Flooring Renovation", "Jordan Harper", "Interior renovation", "Orleans, Ottawa, ON", 65, "In progress", -7, 19, "Alex, Sam"),
        ("p-002", "Westboro Backyard Transformation", "Morgan Lee", "Landscaping", "Westboro, Ottawa, ON", 15, "Scheduled", 5, 40, "Jamie, Taylor"),
        ("p-003", "Kanata Front Entrance", "Casey Bennett", "Hardscaping", "Kanata, Ottawa, ON", 85, "In progress", -21, 4, "Taylor, Alex"),
        ("p-004", "Barrhaven Deck & Fence", "Riley James", "Exterior renovation", "Barrhaven, Ottawa, ON", 0, "Planning", 20, 55, "Jamie"),
    ]
    for pid, name, client, category, address, progress, status, start, end, team in samples:
        s["projects"].append({"id": pid, "name": name, "client": client, "category": category, "address": address,
                              "email": client.split()[0].lower() + "@example.com", "phone": "", "progress": progress,
                              "status": status, "start": today(start), "end": today(end), "team": team,
                              "description": "Renovation and improvement work. Scope and dates subject to confirmation.", "tasks": [], "files": []})
    tasks = [
        ("p-001", "Site preparation", -7, -5, "Alex", "Done"),
        ("p-001", "Vinyl flooring installation", -3, 3, "Sam", "In progress"),
        ("p-001", "Stair and railing finishes", 4, 8, "Alex", "Planned"),
        ("p-001", "Final inspection & handover", 15, 19, "Alex", "Planned"),
        ("p-002", "Material selection", 2, 5, "Jamie", "In progress"),
        ("p-002", "Site excavation", 6, 10, "Taylor", "Planned"),
        ("p-003", "Finishing & cleanup", -1, 4, "Taylor", "In progress"),
        ("p-004", "Confirm design and estimate", 0, 7, "Jamie", "Planned"),
    ]
    for pid, name, start, end, assignee, status in tasks:
        project_by_id(s, pid)["tasks"].append({"id": uid(), "name": name, "start": today(start), "end": today(end), "assignee": assignee, "status": status})
    v = version_for(s["projects"][0], s["company"])
    v.update(date=today(-12), deposit=1500.0, notes="Price includes labour but not materials. Extra work requires an approved change.",
             items=[{"desc": "Remove and dispose of existing carpet. Install selected vinyl flooring with quarter-round trim and transition strips in three bedrooms and closets (approx. 570 sq. ft.).", "qty": 1.0, "price": 2200.0},
                    {"desc": "Remove carpet and existing railing as required. Install selected vinyl flooring and stairs, trim and reinstall the railing.", "qty": 1.0, "price": 2740.0}])
    q = create_quote(s, "p-001", v)
    v["items"][0]["price"] = 2400.0
    revise(s, q, v, "Revised flooring scope")
    transition(s, q, "Sent"); transition(s, q, "Accepted")
    c = convert(s, q); transition(s, c, "Signed")
    i = convert(s, c); transition(s, i, "Issued")
    record_payment(s, i, 1500.0, today(-3), "E-transfer", "Demo deposit")
    v2 = version_for(s["projects"][1], s["company"])
    v2.update(items=[{"desc": "Interlock patio installation", "qty": 1.0, "price": 7400.0},
                     {"desc": "Garden beds and grading", "qty": 1.0, "price": 2100.0}],
              deposit=2000.0, notes="Material selection subject to client approval.")
    q2 = create_quote(s, "p-002", v2); transition(s, q2, "Sent")
    v3 = version_for(s["projects"][3], s["company"])
    v3["items"] = [{"desc": "Deck and fence renovation", "qty": 1.0, "price": 4800.0}]
    create_quote(s, "p-004", v3)
    return s


def scoped(state, role, project_ids=()):
    """Return only records that this role should be able to render."""
    if role == "admin":
        return deepcopy(state)
    out = blank()
    out["company"] = deepcopy(state["company"])
    out["revision"] = state["revision"]
    if role == "employee":
        out["projects"] = deepcopy(state["projects"])
        for p in out["projects"]:
            p["email"] = p["phone"] = ""
        return out
    allowed = set(project_ids)
    for p in state["projects"]:
        if p["id"] in allowed and active(p):
            copy = deepcopy(p)
            copy["team"] = ""
            for task in copy["tasks"]:
                task["assignee"] = ""
            copy["files"] = [f for f in copy["files"] if f.get("shared")]
            out["projects"].append(copy)
    visible = {p["id"] for p in out["projects"]}
    for d in state["docs"]:
        if d["projectId"] in visible and d["status"] != "Draft":
            copy = deepcopy(d)
            copy["currentRevision"] = len(copy["versions"])
            copy["versions"] = [latest(copy)]
            copy["statusHistory"] = []
            out["docs"].append(copy)
    return out


def add_file(state, project_id, name, mime, content, category, shared):
    if mime not in FILE_TYPES or not content or len(content) > FILE_MAX:
        raise ValueError("Choose a JPG, PNG, WebP or PDF under 3 MB.")
    project = project_by_id(state, project_id)
    if not project:
        raise ValueError("Project unavailable.")
    project["files"].append({"id": uid(), "name": name, "mime": mime, "content": base64.b64encode(content).decode("ascii"),
                             "category": category, "shared": bool(shared), "date": today()})
    event(state, f"Uploaded {name}")


def password_hash(password):
    salt = secrets.token_hex(16)
    hashed = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1)
    return salt + ":" + hashed.hex()


def verify_password(password, encoded):
    try:
        salt, expected = encoded.split(":")
        actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def add_user(state, name, email, password, role, project_ids=()):
    email = email.strip().lower()
    if role not in {"admin", "employee", "client"} or not name.strip() or "@" not in email or len(password) < 12:
        raise ValueError("Enter name, email and a strong password of 12+ characters.")
    if any(u["email"] == email for u in state["users"]):
        raise ValueError("An account with that email already exists.")
    if role == "client" and (not project_ids or any(not project_by_id(state, p) for p in project_ids)):
        raise ValueError("Assign the client to at least one project.")
    state["users"].append({"id": uid(), "name": name.strip(), "email": email, "passwordHash": password_hash(password),
                           "role": role, "projectIds": list(project_ids), "active": True})


def authenticate(state, email, password):
    user = next((u for u in state["users"] if u["email"] == email.strip().lower() and u["active"]), None)
    return user if user and verify_password(password, user["passwordHash"]) else None


def encoded_state(state):
    raw = json.dumps(state, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    if len(raw.encode()) > WORKSPACE_MAX:
        raise ValueError("Workspace storage limit reached. Back up the database and migrate large files to object storage.")
    return raw


class Store:
    """Single-workspace transaction store. PostgreSQL is optional; use a durable DB for shared cloud mode."""
    def __init__(self, database_url="", sqlite_path="data/stoneway.sqlite3"):
        self.url = database_url
        self.path = sqlite_path
        self.pg = bool(database_url)
        if not self.pg:
            Path(sqlite_path).parent.mkdir(parents=True, exist_ok=True)

    def connect(self):
        if self.pg:
            import psycopg
            return psycopg.connect(self.url, connect_timeout=10)
        return sqlite3.connect(self.path, timeout=10)

    def initialize(self, first_admin_email, first_admin_password, sample=False):
        with self.connect() as con:
            con.execute("CREATE TABLE IF NOT EXISTS stoneway_workspace (id INTEGER PRIMARY KEY, revision INTEGER NOT NULL, payload TEXT NOT NULL)")
            row = con.execute("SELECT id FROM stoneway_workspace WHERE id=1").fetchone()
            if row:
                return
            s = seed() if sample else blank()
            add_user(s, "Stoneway Administrator", first_admin_email, first_admin_password, "admin")
            param = "%s" if self.pg else "?"
            con.execute(f"INSERT INTO stoneway_workspace(id,revision,payload) VALUES (1,0,{param}) ON CONFLICT(id) DO NOTHING", (encoded_state(s),))

    def load(self):
        with self.connect() as con:
            r = con.execute("SELECT payload FROM stoneway_workspace WHERE id=1").fetchone()
        if not r:
            raise RuntimeError("Workspace has not been initialized.")
        return json.loads(r[0])

    def save(self, new_state, expected_revision):
        state = deepcopy(new_state)
        state["revision"] = expected_revision + 1
        raw = encoded_state(state)
        param = "%s" if self.pg else "?"
        with self.connect() as con:
            result = con.execute(f"UPDATE stoneway_workspace SET revision={param}, payload={param} WHERE id=1 AND revision={param}",
                                 (state["revision"], raw, expected_revision))
            if result.rowcount != 1:
                raise ValueError("Another administrator updated the workspace. Refresh your data and try again.")
        return state
