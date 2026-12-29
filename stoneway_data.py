"""Stoneway data model, calculations and optional shared database for Streamlit."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
from io import BytesIO
from zipfile import BadZipFile, ZipFile
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from uuid import uuid4, UUID
from zoneinfo import ZoneInfo

STONEWAY_RELEASE = "11.3"

PROJECT_STATUSES = ["Planning", "Scheduled", "In progress", "On hold", "Completed", "Cancelled"]
TASK_STATUSES = ["Planned", "In progress", "Done", "On hold"]
DOC_TYPES = ["Quote", "Contract", "Invoice"]
PAYMENT_METHODS = ["E-transfer", "Cash", "Cheque", "Bank transfer", "Card", "Other"]
CATEGORIES = ["Landscaping", "Hardscaping", "Interior renovation", "Exterior renovation", "Other"]
FILE_TYPES = {"image/jpeg", "image/png", "image/webp", "application/pdf"}
DOCUMENT_FILE_MIMES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "csv": "text/csv",
    "txt": "text/plain",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
}
WORK_UNITS = ["Lump sum","each","sq. ft.","linear ft.","hours","days","sq. m.","m","cu. ft.","cu. yd.","cu. m.","lot"]
DOCUMENT_CATEGORIES = ["Agreement / contract", "Quote / estimate", "Invoice / receipt", "Permit / approval", "Design / specification", "Other"]
FILE_MAX = 3 * 1024 * 1024
WORKSPACE_MAX = 28 * 1024 * 1024
NOTIFICATION_LIMIT = 1000
PROJECT_TIMEZONE = ZoneInfo("America/Toronto")
PROJECT_CODE_RE = re.compile(r"PRJ-(\d{4})-(\d{3,})\Z")


# Editable starting point, not a certified legal agreement or prescribed legal notice.
LEGACY_DEFAULT_CONTRACT_TERMS = [
    {"title": "Scope of work and materials", "body": "The accepted quotation and commercial schedule define the work, included materials and exclusions. Work or materials not expressly included are outside the scope unless approved in writing."},
    {"title": "Contract price and payments", "body": "The commercial page lists the price, taxes and required deposit. Received deposits are credited against the price. Unless stated otherwise in the special conditions, the balance is due on completion, subject to applicable statutory holdbacks and approved changes."},
    {"title": "Changes and additional work", "body": "Changes to scope, materials, price or schedule require written agreement by both parties before proceeding. Additional work must identify its cost and schedule effect."},
    {"title": "Site access, permits and preparation", "body": "The client will provide reasonable access and identify known limitations. The parties will agree responsibility for permits, approvals, utilities and site preparation before work starts. The contractor will maintain safe working practices and reasonable housekeeping."},
    {"title": "Existing conditions and delays", "body": "The contractor will notify the client of concealed defects, unsuitable ground, unsafe conditions or other unforeseen circumstances and discuss impacts before proceeding with affected work. Weather, supply and access delays will be communicated promptly."},
    {"title": "Completion, deficiencies and handover", "body": "The parties will review the completed scope and document outstanding deficiencies. The contractor will address deficiencies for which it is responsible. Final payment and any retention or holdback are subject to the agreement and applicable law."},
    {"title": "Warranty", "body": "Agree workmanship warranty duration, coverage and exclusions in the special conditions before signing. Applicable manufacturer warranties and non-waivable statutory rights or warranties remain unaffected."},
    {"title": "Cancellation and termination", "body": "Cancellation, termination, notice and refunds are governed by the agreement and applicable law. Mandatory consumer rights are not waived. Where required, attach the prescribed cancellation notice and disclosures before signing."},
    {"title": "Resolution of concerns", "body": "The parties will communicate concerns in writing and make reasonable efforts to resolve disputes. Rights or remedies that cannot lawfully be waived remain unaffected."},
]


DEFAULT_CONTRACT_TERMS = [
    {"title": "Agreement, quotation and scope", "body": "Stoneway Landscaping & Renovation (Stoneway) and the Client agree to the work, quantities, specifications, materials, exclusions and price in this agreement and its referenced accepted quotation. Unless otherwise stated in the quotation, Stoneway's normal quotation validity is seven calendar days including its issue date; an expired quotation must be reconfirmed in writing. Discounts expire as specified in the quotation. This agreement is effective when signed by both parties, subject to applicable rights of cancellation. The required deposit is payable before mobilization as agreed."},
    {"title": "Contract price, deposit and payment schedule", "body": "All amounts are in Canadian dollars. The commercial schedule sets the contract price, applicable taxes and required deposit. The deposit is part of, not additional to, the contract price and is credited when actually received. Payment is by the methods stated on the commercial schedule. Progress payments relate to the agreed milestones or measured work completed, not to unperformed work. The final invoice reflects the agreed work, approved changes and actual payments received, subject to statutory holdbacks and valid disputes."},
    {"title": "Invoice payment terms and statutory holdback", "body": "The invoice payment period stated in this agreement runs from receipt of the relevant invoice. The usual periods are seven calendar days for residential projects and 28 calendar days for commercial projects; Net 30 may be agreed for a commercial project only where permitted by law. Where Ontario's Construction Act applies, its proper-invoice, prompt-payment, notice of non-payment, holdback (including the applicable 10% statutory holdback), release and other mandatory requirements govern. Pay undisputed amounts when due; lawful holdbacks and disputed amounts are not late payments."},
    {"title": "Late payments and suspension", "body": "Stoneway may charge simple interest of 2% per month (24% per annum, not compounded) on undisputed amounts that are lawfully overdue, to the extent permitted by law. Interest does not accrue on amounts lawfully withheld or before the applicable payment deadline. After reasonable written notice and opportunity to remedy a material payment default, Stoneway may suspend the affected project where lawful and agree a revised schedule. Collection costs are recoverable only as permitted by law or awarded by the appropriate authority. Separate projects are not automatically suspended for a dispute on another project."},
    {"title": "Changes, extra work and price adjustments", "body": "No additional charge, material substitution, omission, price increase or change of scope will be imposed unilaterally. Both parties must approve a written change order identifying the revised scope, price (or pricing method), taxes and schedule before the changed work proceeds, except urgent safety measures lawfully necessary to protect people or property. Document actual quantity adjustments for unit-price work using the agreed rates and written approval. For consumer estimates, Ontario's statutory 10% limit applies unless a lawful amendment for additional or different goods or services is agreed. Material and fuel increases alone do not authorize an automatic increase."},
    {"title": "Work schedule, delays and coordination", "body": "The planned start and target completion dates appear in the agreement. Stoneway will use reasonable efforts to meet them and advise the Client promptly of material changes. Weather, supply disruptions, permit delays, concealed conditions, authorized changes and events genuinely beyond either party's reasonable control may justify a reasonable extension. Stoneway will mitigate avoidable delays and provide an updated schedule. The Client should request schedule changes as early as practicable, preferably at least 14 days ahead. Any unavoidable, reasonable additional cost caused by a requested change must be agreed in writing or otherwise lawfully recoverable."},
    {"title": "Concealed conditions and safety", "body": "If Stoneway encounters unknown utilities, unsuitable soils, structural defects, water damage, hazardous materials or other conditions outside the agreed scope, it will stop the affected work as needed, make the area reasonably safe, notify the Client and propose options. No extra work proceeds without written authorization except permitted emergency safety measures. Any impact on cost or dates will be documented. Stoneway will not knowingly proceed with work that would be unsafe or violate applicable requirements. Declining recommended corrective work does not waive unrelated rights or warranties."},
    {"title": "Client preparation, access and utilities", "body": "The Client will provide reasonably safe access to the agreed work area, remove vehicles and personal items, secure pets and advise Stoneway of known site restrictions and concealed private services. Water, electricity and other site services will be provided as expressly agreed. The Client need not remain on site but should designate a reachable representative who can give written instructions. Stoneway will give reasonable notice and opportunity to resolve access issues before rescheduling. No automatic waiting fee or fixed penalty applies; additional charges require written agreement or another lawful basis."},
    {"title": "Permits, locates, approvals and compliance", "body": "Before starting, the parties will record who obtains and pays for required permits, zoning approvals, utility locates, inspections and any necessary professional design. Stoneway will confirm that required approvals and locates for its work are in place before proceeding and perform the work in accordance with applicable laws, codes and approved plans. The Client shall disclose known private utilities and provide necessary owner authorizations. Municipal utility valves or service posts are adjusted by the authorized utility or municipality where required; related cost and scheduling responsibilities must be agreed in writing."},
    {"title": "Subcontractors, insurance and workmanship", "body": "Stoneway may engage suitably qualified subcontractors and remains responsible for the contracted work it delegates. The agreement or special conditions will identify known subcontracted trades and responsibility for their payment. Stoneway will maintain applicable worker coverage and commercial general liability insurance appropriate to the work, and provide evidence where applicable or reasonably requested. Work will be performed with reasonable care and skill, using agreed materials and safe work practices."},
    {"title": "Existing property, protection and damage", "body": "The parties should identify existing damage, sensitive finishes, utilities and adjacent landscaping before work begins. Stoneway will take reasonable protective measures and repair or otherwise address damage for which it is responsible. Pre-existing defects and damage independently caused by disclosed site conditions or third parties are excluded to the extent they are not attributable to Stoneway. The Client should report concerns promptly; absence from the final inspection does not automatically waive a valid claim. Neither party is released from liability that cannot lawfully be excluded."},
    {"title": "Landscaping, interlock and drainage conditions", "body": "Where applicable, the parties will agree on grading, drainage, tie-ins, elevations and limits of work before installation. Stoneway will seek positive drainage away from buildings where feasible within the agreed design and lawful discharge arrangements. Existing road/garage elevations, settlement, frost, roots and adjoining surfaces may limit feasible grading. If additional design, drainage works, root management or municipal involvement is needed, discuss options and authorize them in writing before proceeding. Root cutting requires necessary consent and approvals. Stoneway will provide installation-specific instructions for vehicle access, cleaning and maintenance."},
    {"title": "Limited landscaping and interlock warranty", "body": "For Stoneway-installed interlock/hardscape, Stoneway provides a limited workmanship warranty of three years for breakage attributable to installation and one year for sinking, tilting or lateral movement attributable to installation, measured from actual completion. Normal efflorescence, temporary tire marks and normal weathering are not in themselves defects. Frost movement, root damage, external damage and misuse are excluded only to the extent not attributable to Stoneway's work. Sealing and routine sanding are excluded unless expressly included. This warranty is not restricted to a single claim; valid covered defects will be assessed and reasonably remedied. Statutory rights and applicable manufacturer warranties remain unaffected."},
    {"title": "Renovation and other project warranties", "body": "Any express workmanship warranty for interior renovation or other services not covered by the landscaping clause, including its duration, coverage and exclusions, must be specified in the project particulars before signing. Provide applicable product and manufacturer warranty information and maintenance instructions. Notify Stoneway reasonably promptly of a suspected defect and provide reasonable access for assessment. An exclusion applies only to loss attributable to the excluded cause; it does not remove mandatory legal rights, warranties or remedies."},
    {"title": "Inspection, deficiencies and handover", "body": "At actual completion the parties will arrange a walkthrough or equivalent written handover and record remaining deficiencies, agreed corrective work, responsible parties and expected resolution dates. Stoneway will address deficiencies for which it is responsible. A walkthrough, payment, absence from inspection or portal expiry does not waive a latent defect or statutory entitlement. Lawful payment, lien, holdback, warranty and dispute rights continue after completion."},
    {"title": "Residential cancellation and deposit refunds", "body": "Where this is a residential consumer agreement, Stoneway permits cancellation from entering into the agreement until 15 calendar days after receipt of its signed copy, in addition to any longer or other rights provided by law. Where Ontario direct-agreement rules apply, statutory cancellation rights (including the applicable 10-day cooling-off period) and refund obligations take priority. If cancellation is received during Stoneway's voluntary period, it will refund the deposit within 15 calendar days of notice, subject only to lawfully recoverable work or materials specifically requested for delivery during that period. Supply all applicable prescribed cancellation information separately; this clause is not a substitute for a prescribed notice."},
    {"title": "Other cancellation, termination and costs", "body": "Outside a statutory or agreed penalty-free cancellation period, a party may terminate in accordance with this agreement and applicable law. Give written notice and, where appropriate, a reasonable opportunity to remedy a material breach. Account for completed authorized work, provided materials and reasonable, documented non-recoverable costs lawfully payable, credit all deposits, minimize avoidable losses and refund any excess. No blanket deposit forfeiture, automatic liquidated damages or double recovery applies. If Stoneway cancels before mobilization without Client default, return unearned deposits; statutory rights and any legally recoverable remedies remain available."},
    {"title": "Project photographs, privacy, signage and portal", "body": "Stoneway may document the work for delivery, quality control, warranty and project communications, handling personal information only for legitimate disclosed purposes and in accordance with applicable privacy requirements. Approved project records may be shared securely with the authorized Client. Marketing publication, identifiable photographs and advertising signs require separate voluntary consent; removal of a sign does not automatically trigger a penalty. The portal normally remains available for 15 days after the actual completion is recorded, then expires for that project. Stoneway will separately provide the signed agreement, required notices and invoices in a form the Client can retain. Portal expiry does not affect legal or warranty rights."},
    {"title": "Dispute resolution and general provisions", "body": "Raise concerns in writing and allow a reasonable opportunity for discussion and resolution. Nothing prevents either party from exercising lawful consumer, lien, adjudication, court or other remedies. This agreement is governed by Ontario law and applicable federal Canadian law. It and its incorporated written schedules, applicable disclosures and signed change orders form the entire agreement. Changes and assignments require written agreement except as permitted by law. If a clause is unenforceable, the remainder continues to the extent lawful. Counterparts and electronic signatures may be used where legally permitted. Each party is free to obtain independent advice before signing."},
]


CONTRACT_PROJECT_TYPES = ["Residential", "Commercial"]
CONTRACT_PAYMENT_DAYS = {"Residential": 7, "Commercial": 28}


def ensure_contract_template(state):
    """Upgrade only the previous stock template; preserve all custom terms and stored revisions."""
    existing=state.get("contractTemplate")
    if not existing or existing==LEGACY_DEFAULT_CONTRACT_TERMS:
        state["contractTemplate"]=deepcopy(DEFAULT_CONTRACT_TERMS)
        return True
    return False


def contract_template(state):
    """A copy keeps later template changes from altering prior contracts."""
    terms=state.get("contractTemplate")
    return deepcopy(DEFAULT_CONTRACT_TERMS if not terms or terms==LEGACY_DEFAULT_CONTRACT_TERMS else terms)


def default_contract_details(state, quote_version, project_id):
    project = project_by_id(state, project_id) or {}
    start = quote_version.get("approximateStart") or project.get("start") or today()
    return {
        "startDate": start,
        "clientSignatory": quote_version.get("client", ""),
        "companySignatory": "",
        "companyTitle": "Authorized representative",
        "terms": contract_template(state),
        "projectType": "Residential",
        "invoiceDays": CONTRACT_PAYMENT_DAYS["Residential"],
        "paymentSchedule": "Required deposit before mobilization; progress invoices for agreed work completed, with final account on completion, subject to applicable holdbacks and payment rights.",
        "specialConditions": "",
    }


def validate_contract_terms(terms):
    if not isinstance(terms, list) or not terms or len(terms) > 30:
        raise ValueError("Provide at least one and no more than 30 contract conditions.")
    for term in terms:
        if not isinstance(term, dict) or not str(term.get("title", "")).strip() or not str(term.get("body", "")).strip():
            raise ValueError("Each condition requires a heading and text.")
        if len(term["title"]) > 140 or len(term["body"]) > 4500:
            raise ValueError("Keep each clause heading under 140 characters and clause text under 4,500 characters.")


def validate_contract_details(details, version):
    if not isinstance(details, dict):
        raise ValueError("Add terms and conditions to the contract.")
    validate_contract_terms(details.get("terms"))
    if details.get("projectType") is not None and details["projectType"] not in CONTRACT_PROJECT_TYPES:
        raise ValueError("Choose Residential or Commercial project type.")
    if details.get("invoiceDays") is not None:
        days=details["invoiceDays"]
        if type(days) is not int or not 1<=days<=90:
            raise ValueError("Invoice payment period must be 1 to 90 calendar days.")
    if len(str(details.get("paymentSchedule",""))) > 4500:
        raise ValueError("Keep the payment schedule under 4,500 characters.")
    try:
        start = date.fromisoformat(details["startDate"])
        end = date.fromisoformat(version["completion"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Enter a start date and completion date for the contract.") from exc
    if start > end:
        raise ValueError("The planned start date cannot be after completion.")
    if len(str(details.get("specialConditions", ""))) > 4500:
        raise ValueError("Keep special conditions under 4,500 characters; add separate clauses if needed.")
    for name in ("clientSignatory", "companySignatory", "companyTitle"):
        if len(str(details.get(name, ""))) > 160:
            raise ValueError("Signature names and roles must be 160 characters or fewer.")


def eligible_quotes(state):
    used = {d.get("sourceId") for d in state["docs"] if d["type"] == "Contract"}
    return [d for d in state["docs"] if d["type"] == "Quote" and d["status"] == "Accepted" and d["id"] not in used]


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


def line_amount(item):
    return cents(decimal(item["qty"]) * decimal(item["price"]))


def task_amount(items):
    return sum((line_amount(item) for item in items),Decimal("0.00"))


def grouped_work(version):
    """Return normalized task/item pairs; legacy revisions retain flat rows."""
    if "workTasks" not in version:
        return None
    items_by_task={t["id"]:[] for t in version["workTasks"]}
    for item in version["items"]:
        if item.get("taskId") in items_by_task:
            items_by_task[item["taskId"]].append(item)
    return [(task,items_by_task[task["id"]]) for task in version["workTasks"]]


def editor_work(version, new=False):
    """Build a fresh editor model without changing the original document."""
    grouped=grouped_work(version)
    if grouped is not None:
        return [{"id":task["id"],"title":task["title"],"showPrices":task.get("showPrices",True),
                 "items":[{"id":uid(),**deepcopy(item),"unit":item.get("unit","Lump sum")} for item in items]}
                for task,items in grouped]
    return [{"id":uid(),"title":"" if new else "Scope of work","showPrices":True,
             "items":[{"id":uid(),**deepcopy(item),"unit":item.get("unit","Lump sum")} for item in version["items"]]}]


def calc(version):
    subtotal = task_amount(version["items"])
    discount = min(subtotal, max(Decimal("0"), cents(version.get("discount"))))
    taxable = subtotal - discount
    tax = cents(taxable * decimal(version.get("tax")) / Decimal(100))
    return {k: float(v) for k, v in {"subtotal": subtotal, "discount": discount, "taxable": taxable, "hst": tax, "total": taxable + tax}.items()}


def deposit_amount(version, total=None):
    """Required deposit in CAD. Percentage mode uses the final tax-inclusive total."""
    mode=version.get("depositMode","fixed")
    if mode=="fixed":
        return cents(version.get("deposit",0))
    if mode!="percentage":
        raise ValueError("Choose a fixed amount or percentage for the deposit.")
    if "depositPercent" not in version:
        raise ValueError("Enter a deposit percentage.")
    percent=decimal(version["depositPercent"])
    if not 0<=percent<=100:
        raise ValueError("Deposit percentage must be between 0 and 100%.")
    base=cents(calc(version)["total"] if total is None else total)
    return cents(base*percent/Decimal(100))


def normalize_deposit(version):
    """Snapshot the computed amount on new revisions, without modifying legacy records."""
    if "depositMode" in version:
        version["deposit"]=float(deposit_amount(version))
        if version["depositMode"]=="fixed":
            version.pop("depositPercent",None)
    return version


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


CLIENT_PORTAL_GRACE_DAYS = 15


def completion_time(project):
    """Trust only an actual, timezone-aware completion recorded by the app."""
    try:
        value=datetime.fromisoformat(project.get("completedAt",""))
        return value.astimezone(timezone.utc) if value.tzinfo is not None else None
    except (TypeError,ValueError,OverflowError):
        return None


def client_access_deadline(project):
    completed=completion_time(project)
    if project.get("status")!="Completed" or completed is None:
        return None
    try:
        return completed+timedelta(days=CLIENT_PORTAL_GRACE_DAYS)
    except OverflowError:
        return None


def client_access_open(project,now=None):
    """Clients retain read-only portal access for 15 days after actual completion.
    Cancellation is immediate; old completions without a timestamp remain closed.
    """
    if active(project):
        return True
    if project.get("status")!="Completed":
        return False
    now=now or datetime.now(timezone.utc)
    completed=completion_time(project)
    deadline=client_access_deadline(project)
    return bool(completed and deadline and completed<=now<deadline)


def stamp_project_completion(project,previous=None,now=None):
    """Record completion once, on the administrator's transition to Completed."""
    if project.get("status")!="Completed":
        project.pop("completedAt",None)
    elif previous and previous.get("status")=="Completed":
        if completion_time(previous):
            project["completedAt"]=previous["completedAt"]
        else:
            project.pop("completedAt",None)  # No invented completion date on legacy records.
    else:
        moment=now or datetime.now(timezone.utc)
        if moment.tzinfo is None:
            raise ValueError("Completion timestamp must include a timezone.")
        project["completedAt"]=moment.astimezone(timezone.utc).isoformat()


def blank():
    return {
        "schema": 1, "revision": 0, "counters": {"Quote": 130, "Contract": 90, "Invoice": 100},
        "projectCounters": {},
        "company": {"name": "Stoneway Landscaping & Renovation", "phone": "613 890 1000",
                    "email": "info@stonewaylandscape.ca", "hst": "", "address": "",
                    "payment": "E-transfer / Cash / Cheque"},
        "projects": [], "docs": [], "events": [], "users": [], "notifications": [], "accessAudit": [],
        "contractTemplate": deepcopy(DEFAULT_CONTRACT_TERMS),
    }


def next_number(state, kind):
    state["counters"][kind] += 1
    return f"{kind[0] if kind != 'Invoice' else 'I'}-{state['counters'][kind]:04d}"


def project_year(moment=None):
    """The year of project registration in Stoneway's Ontario business timezone."""
    if moment is None:
        return datetime.now(PROJECT_TIMEZONE).year
    if isinstance(moment, str):
        moment = datetime.fromisoformat(moment)
    if isinstance(moment, datetime):
        if moment.tzinfo is not None:
            moment = moment.astimezone(PROJECT_TIMEZONE)
        return moment.year
    if isinstance(moment, date):
        return moment.year
    raise ValueError("Invalid project creation date.")


def _project_code_parts(code):
    match = PROJECT_CODE_RE.fullmatch(code) if isinstance(code, str) else None
    if not match:
        raise ValueError("Invalid project reference. Expected PRJ-YYYY-NNN.")
    year, number = int(match[1]), int(match[2])
    if not 1 <= year <= 9999 or number < 1 or code != f"PRJ-{year:04d}-{number:03d}":
        raise ValueError("Invalid project reference sequence.")
    return str(year).zfill(4), number


def _project_counter_index(state):
    """Validate references and retain the highest ever allocated number for each year."""
    raw = state.get("projectCounters", {})
    if not isinstance(raw, dict):
        raise ValueError("Invalid project number counters.")
    counters = {}
    for year, value in raw.items():
        if not isinstance(year, str) or not re.fullmatch(r"\d{4}",year) or int(year)<1 or type(value) is not int or value<0:
            raise ValueError("Invalid project number counter.")
        counters[year] = value
    used = set()
    for project in state["projects"]:
        code = project.get("projectCode")
        if not code:
            continue
        year, number = _project_code_parts(code)
        if code in used:
            raise ValueError(f"Duplicate registered project ID {code}. Resolve the records before allocating new IDs.")
        used.add(code)
        counters[year] = max(counters.get(year, 0), number)
    return counters


def _allocate_project_code(counters, year):
    key = f"{int(year):04d}"
    if not 1 <= int(year) <= 9999:
        raise ValueError("Invalid project ID year.")
    counters[key] = counters.get(key, 0) + 1
    return f"PRJ-{key}-{counters[key]:03d}"


def ensure_project_codes(state, assigned_at=None):
    """One-time forward-compatible upgrade; do not change internal IDs or historical version content.

    Old projects with an actual recorded creation timestamp use that year.
    Where the older app recorded no creation timestamp, use the year the ID
    is first assigned, explicitly marking it as a legacy assignment.
    """
    changed = False
    assigned_at = assigned_at or timestamp()
    counters = _project_counter_index(state)
    # Legacy projects are stored newest first in ordinary workspaces. Allocate
    # from the oldest stored position first; never infer creation dates from schedules.
    for project in reversed(state["projects"]):
        if project.get("projectCode"):
            continue
        recorded = project.get("createdAt")
        if recorded:
            try:
                year = project_year(recorded)
                basis = "created"
            except (ValueError,TypeError):
                year = project_year(assigned_at)
                basis = "legacy_assignment"
        else:
            year = project_year(assigned_at)
            basis = "legacy_assignment"
        project["projectCode"] = _allocate_project_code(counters, year)
        project["projectCodeBasis"] = basis
        project["projectCodeAssignedAt"] = assigned_at
        changed = True
    if state.get("projectCounters") != counters:
        state["projectCounters"] = counters
        changed = True
    codes = {p["id"]: p["projectCode"] for p in state["projects"]}
    for doc in state["docs"]:
        expected = codes.get(doc["projectId"])
        if not expected:
            raise ValueError("A document references a project that is unavailable.")
        if doc.get("projectCode") and doc["projectCode"] != expected:
            raise ValueError("A document's project ID conflicts with its linked project. Review before changing the records.")
        if not doc.get("projectCode"):
            doc["projectCode"] = expected
            changed = True
    return changed


def create_project(state, value, created_at=None):
    """Allocate the project ID on successful registration, not while filling the form."""
    if not str(value.get("name","")).strip() or not str(value.get("client","")).strip():
        raise ValueError("Enter project and client names.")
    if any(p["id"]==value.get("id") for p in state["projects"]):
        raise ValueError("This project already exists.")
    created_at = created_at or timestamp()
    year = project_year(created_at)
    ensure_project_codes(state, assigned_at=created_at)
    project = deepcopy(value)
    project["id"] = project.get("id") or uid()
    project["createdAt"] = created_at
    project["projectCode"] = _allocate_project_code(state["projectCounters"], year)
    project["projectCodeBasis"] = "created"
    project["projectCodeAssignedAt"] = created_at
    stamp_project_completion(project)
    state["projects"].insert(0,project)
    event(state, f"Registered {project['projectCode']} · {project['name']}")
    return project["id"]


def event(state, text):
    state["events"].insert(0, {"id": uid(), "text": text, "at": timestamp()})
    state["events"] = state["events"][:150]


def version_for(project, company):
    return {"title": project["name"], "client": project["client"], "address": project["address"],
            "email": project.get("email", ""), "phone": project.get("phone", ""),
            "date": today(), "approximateStart": project.get("start") or today(),
            "completion": project.get("end", today(30)), "due": today(30),
            "items": [{"desc": "", "qty": 1.0, "price": 0.0}], "tax": 13.0, "discount": 0.0,
            "deposit": 0.0, "notes": "", "payment": company["payment"], "company": deepcopy(company),
            "reason": "Initial issue", "createdAt": timestamp()}


def project_by_id(state, project_id):
    return next((p for p in state["projects"] if p["id"] == project_id), None)


def doc_by_id(state, doc_id):
    return next((d for d in state["docs"] if d["id"] == doc_id), None)


def project_quotes(state, project_id):
    """Existing quotation series (legacy workspaces may have more than one)."""
    return [d for d in state["docs"] if d["type"] == "Quote" and d["projectId"] == project_id]


def projects_without_quotes(state):
    """Only projects with no existing quote are eligible to receive a number."""
    quoted_ids = {d["projectId"] for d in state["docs"] if d["type"] == "Quote"}
    return [p for p in state["projects"] if p["id"] not in quoted_ids]


def duplicate_quote_projects(state):
    counts = {}
    for d in state["docs"]:
        if d["type"] == "Quote":
            counts[d["projectId"]] = counts.get(d["projectId"], 0) + 1
    return [p for p in state["projects"] if counts.get(p["id"], 0) > 1]


def validate_version(v):
    if not str(v.get("title", "")).strip() or not str(v.get("client", "")).strip():
        raise ValueError("A project title and client name are required.")
    if not v.get("items"):
        raise ValueError("Add at least one line item.")
    for item in v["items"]:
        if not str(item.get("desc", "")).strip() or decimal(item["qty"]) <= 0 or decimal(item["price"]) < 0:
            raise ValueError("Every line item needs a description, positive quantity and non-negative price.")
    if "workTasks" in v:
        tasks=v["workTasks"]
        if not isinstance(tasks,list) or not tasks:
            raise ValueError("Add at least one main task.")
        task_ids=set()
        for task in tasks:
            if not isinstance(task,dict) or not isinstance(task.get("id"),str) or not task["id"] or task["id"] in task_ids:
                raise ValueError("Invalid or duplicate task ID.")
            if not isinstance(task.get("title"),str) or not task["title"].strip() or len(task["title"])>200:
                raise ValueError("Enter a main task name (up to 200 characters).")
            if not isinstance(task.get("showPrices"),bool):
                raise ValueError("Select whether to show subtask prices.")
            task_ids.add(task["id"])
        used=set()
        for item in v["items"]:
            if not isinstance(item.get("taskId"),str) or item["taskId"] not in task_ids:
                raise ValueError("Each subtask must belong to a main task.")
            if not isinstance(item.get("unit"),str) or item["unit"] not in WORK_UNITS:
                raise ValueError("Select a valid unit for each subtask.")
            used.add(item["taskId"])
        if used!=task_ids:
            raise ValueError("Every main task needs at least one subtask.")
    elif any("taskId" in item for item in v["items"]):
        raise ValueError("Subtasks require main tasks.")
    if not 0 <= decimal(v.get("tax")) <= 100:
        raise ValueError("HST must be between 0 and 100%.")
    p = calc(v)
    if not 0 <= decimal(v.get("discount")) <= decimal(p["subtotal"]):
        raise ValueError("Discount must not exceed subtotal.")
    amount=deposit_amount(v,p["total"])
    if v.get("depositMode","fixed")=="fixed" and not 0 <= decimal(v.get("deposit")) <= decimal(p["total"]):
        raise ValueError("Required deposit must be between zero and the total.")
    if not 0<=amount<=decimal(p["total"]):
        raise ValueError("Required deposit must not exceed the total.")
    if v.get("approximateStart"):
        try:
            date.fromisoformat(v["approximateStart"])
        except (TypeError, ValueError) as exc:
            raise ValueError("Enter a valid approximate start date.") from exc
    if v.get("due") and v.get("date") and v["due"] < v["date"]:
        raise ValueError("Payment due date must not be before document date.")


def create_quote(state, project_id, v):
    if not project_by_id(state, project_id):
        raise ValueError("Select an existing project.")
    existing = project_quotes(state, project_id)
    if existing:
        numbers = ", ".join(d["number"] for d in existing)
        raise ValueError(f"This project already has a quotation ({numbers}). Open the existing quote and use New revision.")
    validate_version(v)
    ensure_project_codes(state)
    v = normalize_deposit(deepcopy(v))
    v.update(reason="Initial issue", createdAt=timestamp(), company=deepcopy(state["company"]))
    doc = {"id": uid(), "number": next_number(state, "Quote"), "type": "Quote",
           "projectId": project_id, "projectCode": project_by_id(state,project_id)["projectCode"], "status": "Draft", "versions": [v], "payments": [], "statusHistory": []}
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
    if doc["type"] == "Contract":
        validate_contract_details(v.get("contractDetails"), v)
    if cents(paid(doc)) > cents(calc(v)["total"]):
        raise ValueError("A revised total cannot be less than payments already recorded.")
    v = normalize_deposit(deepcopy(v))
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
    if doc["type"] == "Contract" and next_status == "Signed":
        validate_contract_details(latest(doc).get("contractDetails"), latest(doc))
    doc["status"] = next_status
    doc["statusHistory"].append({"revision": len(doc["versions"]), "status": next_status, "at": timestamp()})
    event(state, f"{doc['number']} marked {next_status.lower()}")


def convert(state, doc_id, contract_details=None, expected_revision=None, target_completion=None):
    source = doc_by_id(state, doc_id)
    if not source or (source["type"], source["status"]) not in {("Quote", "Accepted"), ("Contract", "Signed")}:
        raise ValueError("Source must be accepted or signed before conversion.")
    if expected_revision is not None and len(source["versions"]) != expected_revision:
        raise ValueError("The source quote has a new revision. Reopen the current accepted quote.")
    if any(d.get("sourceId") == doc_id for d in state["docs"]):
        raise ValueError("A linked document already exists.")
    kind = "Contract" if source["type"] == "Quote" else "Invoice"
    ensure_project_codes(state)
    v = normalize_deposit(deepcopy(latest(source)))
    v.update(date=today(), createdAt=timestamp(), reason=f"Converted from {source['number']} R{len(source['versions'])}")
    if kind == "Invoice":
        # Snapshot the signed agreement's agreed invoice period; legacy contracts retain Net 30 default.
        days=(v.get("contractDetails") or {}).get("invoiceDays")
        v["due"] = today(days if type(days) is int and 1<=days<=90 else 30)
        v.pop("contractDetails", None)  # terms stay with the signed contract; invoices retain its source reference
    else:
        v["due"] = ""
        v["company"]=deepcopy(state["company"])
        if target_completion is not None:
            v["completion"] = target_completion
        details = deepcopy(contract_details) if contract_details is not None else default_contract_details(state, v, source["projectId"])
        validate_contract_details(details, v)
        v["contractDetails"] = details
    document = {"id": uid(), "type": kind, "number": next_number(state, kind), "projectId": source["projectId"], "projectCode": source["projectCode"],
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
        create_project(s,{"id": pid, "name": name, "client": client, "category": category, "address": address,
                              "email": client.split()[0].lower() + "@example.com", "phone": "", "progress": progress,
                              "status": status, "start": today(start), "end": today(end), "team": team,
                              "description": "Renovation and improvement work. Scope and dates subject to confirmation.", "tasks": [], "files": []})
    s["projects"].reverse()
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


def scoped(state, role, project_ids=(), actor_id=None):
    """Return only records that this role should be able to render."""
    if state.get("authMode")=="managed":
        u=next((u for u in state["users"] if u["id"]==actor_id and u.get("active") and u.get("authId")),None)
        if not u or u["role"]!=role:
            return blank()
        project_ids=effective_user(state,u).get("projectIds",[])
    if role == "admin":
        return deepcopy(state)
    out = blank()
    out["company"] = deepcopy(state["company"])
    out["revision"] = state["revision"]
    if role == "employee":
        assigned=state.get("authMode")=="managed" or any(
            u["id"]==actor_id and u.get("projectRestricted") for u in state.get("users",[]))
        permitted=set(project_ids)
        out["projects"] = deepcopy([p for p in state["projects"] if not assigned or (p["id"] in permitted and active(p))])
        for p in out["projects"]:
            p["email"] = p["phone"] = ""
            # Employees can review their own submissions; team media remains
            # accessible once approved. Other private/manual documents stay restricted.
            visible_files=[]
            for f in p["files"]:
                own = bool(actor_id and f.get("uploadedById")==actor_id and f.get("uploadedByRole")=="employee")
                if own or (file_section(f)=="media" and file_approval(f)=="Approved"):
                    if not own:
                        f.pop("reviewNote",None)
                    visible_files.append(f)
            p["files"] = visible_files
        return out
    allowed = set(project_ids)
    for p in state["projects"]:
        if p["id"] in allowed and client_access_open(p):
            copy = deepcopy(p)
            copy["team"] = ""
            for task in copy["tasks"]:
                task["assignee"] = ""
            copy["files"] = [f for f in copy["files"] if f.get("shared") and file_approval(f)=="Approved"]
            # Internal review notes and staff identities are never exposed to clients.
            for f in copy["files"]:
                for key in ("reviewNote","reviewedById","reviewedByName","uploadedById","uploadedByName","uploadedByRole"):
                    f.pop(key,None)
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


def file_section(record):
    """Existing uploads remain in Photos & designs."""
    return record.get("section", "media")


def file_approval(record):
    """Previously uploaded administrator files keep their existing sharing status."""
    return record.get("approvalStatus", "Approved")


def pending_project_files(state):
    """Pairs of project and file waiting for administrator review."""
    return [(project, f) for project in state["projects"] for f in project["files"] if file_approval(f)=="Pending"]


def _file_actor(state, actor_id, allowed_roles, demo=False):
    """Validate against the server-owned active user record, not a submitted role."""
    if demo and not state.get("users"):
        actors={"demo-admin":{"id":"demo-admin","name":"Administrator (demo)","role":"admin"},
                "demo-employee":{"id":"demo-employee","name":"Employee (demo)","role":"employee"}}
        user=actors.get(actor_id)
    else:
        user=next((u for u in state.get("users",[]) if u["id"]==actor_id and u.get("active")),None)
    if not user or user["role"] not in allowed_roles or (state.get("authMode")=="managed" and not user.get("authId")):
        raise ValueError("You do not have permission to perform this file action.")
    return user


def document_filename(name):
    name = Path(str(name).replace("\\", "/")).name
    if not name or any(ord(ch)<32 or ord(ch)==127 for ch in name) or len(name)>255:
        raise ValueError("Choose a file with a valid filename.")
    return name


def validate_project_document(name, content):
    """Determine a download MIME from an allowed extension and verify common formats.

    Office documents are stored as files only, never opened or executed by the app.
    """
    extension=Path(name).suffix.lower().lstrip(".")
    mime=DOCUMENT_FILE_MIMES.get(extension)
    if not mime:
        raise ValueError("Choose PDF, DOCX, XLSX, PPTX, CSV, TXT, JPG, PNG or WebP.")
    if extension=="pdf" and b"%PDF-" not in content[:1024]:
        raise ValueError(f"{name} is not a valid PDF file.")
    if extension in {"docx","xlsx","pptx"}:
        required={"docx":"word/document.xml","xlsx":"xl/workbook.xml","pptx":"ppt/presentation.xml"}[extension]
        try:
            with ZipFile(BytesIO(content)) as archive:
                members=archive.namelist()
                # Inspect names only; do not extract untrusted Office content.
                if required not in members or "[Content_Types].xml" not in members or any("vbaproject.bin" in item.lower() for item in members):
                    raise ValueError("Choose a standard non-macro Office document.")
        except (BadZipFile, ValueError) as exc:
            raise ValueError(f"{name} is not a supported non-macro Office document.") from exc
    if extension in {"jpg","jpeg"} and not content.startswith(b"\xff\xd8"):
        raise ValueError(f"{name} is not a valid JPEG image.")
    if extension=="png" and not content.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError(f"{name} is not a valid PNG image.")
    if extension=="webp" and not (content.startswith(b"RIFF") and content[8:12]==b"WEBP"):
        raise ValueError(f"{name} is not a valid WebP image.")
    return mime


def add_file(state, project_id, name, mime, content, category, shared, section="media", uploader=None):
    if not content or len(content) > FILE_MAX:
        raise ValueError("Each file must be non-empty and no larger than 3 MB.")
    name=document_filename(name)
    if section=="documents":
        mime=validate_project_document(name,content)
        if category not in DOCUMENT_CATEGORIES:
            raise ValueError("Select a valid document category.")
    elif section=="media":
        if mime not in FILE_TYPES:
            raise ValueError("Choose a JPG, PNG, WebP or PDF under 3 MB.")
    else:
        raise ValueError("Invalid project file section.")
    project = project_by_id(state, project_id)
    if not project:
        raise ValueError("Project unavailable.")
    pending = bool(uploader and uploader["role"]=="employee")
    record={"id": uid(), "name": name, "mime": mime, "content": base64.b64encode(content).decode("ascii"),
            "category": category, "shared": bool(shared) and not pending, "date": today(), "section": section,
            "approvalStatus": "Pending" if pending else "Approved", "uploadedAt": timestamp()}
    if uploader:
        record.update(uploadedById=uploader["id"],uploadedByName=uploader["name"],uploadedByRole=uploader["role"])
        if not pending:
            record.update(reviewedById=uploader["id"],reviewedByName=uploader["name"],reviewedAt=timestamp())
    project["files"].append(record)
    action="Submitted for review" if pending else "Uploaded"
    event(state, f"{action}: {name} · {project.get('projectCode','Project')}")
    return record["id"]


def upload_project_file(state, project_id, name, mime, content, category, shared, section, actor_id, demo=False):
    """Employees may submit files, but they cannot publish them."""
    uploader=_file_actor(state,actor_id,{"admin","employee"},demo)
    authorize_project(state,uploader,project_id)
    if not content or len(content)>FILE_MAX:
        raise ValueError("Each file must be non-empty and no larger than 3 MB.")
    if section=="media":
        # Only permit media types in the photo/design section, even if a
        # caller forges a filename or browser MIME.
        true_mime=validate_project_document(document_filename(name),content)
        if true_mime not in FILE_TYPES:
            raise ValueError("Choose a valid JPG, PNG, WebP or PDF.")
        mime=true_mime
    return add_file(state,project_id,name,mime,content,category,shared,section,uploader=uploader)


def _find_project_file(state, project_id, file_id):
    project=project_by_id(state,project_id)
    if not project:
        raise ValueError("Project unavailable.")
    f=next((f for f in project["files"] if f["id"]==file_id),None)
    if not f:
        raise ValueError("File no longer available.")
    return project,f


def review_project_file(state, project_id, file_id, approve, note, actor_id, demo=False):
    reviewer=_file_actor(state,actor_id,{"admin"},demo)
    project,f=_find_project_file(state,project_id,file_id)
    if file_approval(f)!="Pending":
        raise ValueError("This file has already been reviewed. Refresh the project.")
    note=str(note or "").strip()
    if len(note)>1000:
        raise ValueError("Keep review notes under 1,000 characters.")
    f.update(approvalStatus="Approved" if approve else "Rejected",
             shared=bool(approve),reviewNote=note,reviewedById=reviewer["id"],
             reviewedByName=reviewer["name"],reviewedAt=timestamp())
    event(state,f"{f['approvalStatus']}: {f['name']} · {project.get('projectCode','Project')}")


def set_project_file_sharing(state, project_id, file_id, shared, actor_id, demo=False):
    _file_actor(state,actor_id,{"admin"},demo)
    project,f=_find_project_file(state,project_id,file_id)
    if file_approval(f)!="Approved":
        raise ValueError("Approve the file before changing its client visibility.")
    f["shared"]=bool(shared)
    event(state,f"{'Shared' if shared else 'Unshared'}: {f['name']} · {project.get('projectCode','Project')}")



def record_document_notifications(before, after, actor_id, demo=False):
    """Record file/document changes in the same transaction as the underlying edit.

    Comparing committed records catches all supported edit paths without interpreting
    free-text activity logs. Existing records do not create retroactive alerts.
    """
    actor=_file_actor(after,actor_id,{"admin","employee"},demo)
    notices=[]
    projects={p["id"]:p for p in before["projects"]}
    current={p["id"]:p for p in after["projects"]}
    def notice(project, kind, target_id, item, action, detail, section=""):
        if not project:
            return
        notices.append({"id":uid(),"at":timestamp(),"projectId":project["id"],
                        "projectCode":project.get("projectCode",""),"projectName":project["name"],
                        "kind":kind,"targetId":target_id,"itemName":str(item),"section":section,
                        "action":action,"detail":detail,"actorId":actor["id"],
                        "actorName":actor["name"],"actorRole":actor["role"],"readBy":[]})
    for pid in dict.fromkeys([*current,*projects]):
        p=current.get(pid) or projects[pid]
        old_files={f["id"]:f for f in projects.get(pid,{}).get("files",[])}
        new_files={f["id"]:f for f in current.get(pid,{}).get("files",[])}
        for fid,f in new_files.items():
            old=old_files.get(fid)
            section=file_section(f)
            item=f["name"]
            if old is None:
                submission=file_approval(f)=="Pending"
                notice(p,"file",fid,item,"New submission" if submission else "File uploaded",
                       "Awaiting administrator approval." if submission else
                       ("Shared with assigned clients." if f.get("shared") and active(p) else "Stored in project files."),
                       section)
            elif file_approval(old)!=file_approval(f):
                status=file_approval(f)
                detail=("Approved and shared with assigned clients." if f.get("shared") and active(p) else
                        "Approved; client access is not active.") if status=="Approved" else "Rejected; not visible to clients."
                notice(p,"file",fid,item,"File "+status.lower(),detail,section)
            elif bool(old.get("shared"))!=bool(f.get("shared")):
                shared=f.get("shared")
                notice(p,"file",fid,item,"File shared" if shared else "File unshared",
                       ("Available to assigned clients on active projects." if shared else "Removed from client view."),section)
            elif any(old.get(k)!=f.get(k) for k in ("name","content","mime","category","section","reviewNote")):
                notice(p,"file",fid,item,"File updated","File contents or details changed.",section)
        for fid,f in old_files.items():
            if fid not in new_files:
                notice(p,"file",fid,f["name"],"File removed","Removed from project files.",file_section(f))
        if pid in projects and pid in current and active(projects[pid])!=active(current[pid]):
            if any(f.get("shared") and file_approval(f)=="Approved" for f in new_files.values()) or any(
                    d["projectId"]==pid and d["status"]!="Draft" for d in after["docs"]):
                notice(p,"project",pid,p["name"],"Client access reopened" if active(p) else "Client access ended",
                       "Project status changed the availability of shared documents.")
    old_docs={d["id"]:d for d in before["docs"]}
    new_docs={d["id"]:d for d in after["docs"]}
    for did,d in new_docs.items():
        old=old_docs.get(did)
        p=current.get(d["projectId"])
        label=d["number"]+" · "+d["type"]
        if old is None:
            notice(p,"document",did,label,d["type"]+" created","Draft created.")
        elif old["versions"]!=d["versions"]:
            notice(p,"document",did,label,d["type"]+" revised",
                   f"Revision R{len(d['versions']):02d} saved. Status: {d['status']}.")
        elif old["status"]!=d["status"]:
            notice(p,"document",did,label,d["type"]+" status changed",f"{old['status']} → {d['status']}.")
        elif old.get("payments",[])!=d.get("payments",[]):
            notice(p,"document",did,label,"Invoice payment updated","Recorded payments or invoice balance changed.")
    for did,d in old_docs.items():
        if did not in new_docs:
            notice(current.get(d["projectId"]) or projects.get(d["projectId"]),"document",did,
                   d["number"]+" · "+d["type"],d["type"]+" removed","Document removed.")
    if notices:
        after["notifications"]=(list(reversed(notices))+after.get("notifications",[]))[:NOTIFICATION_LIMIT]
    return len(notices)


def admin_notifications(state, actor_id, demo=False, unread_only=False):
    _file_actor(state,actor_id,{"admin"},demo)
    return [n for n in state.get("notifications",[]) if not unread_only or actor_id not in n.get("readBy",[])]


def mark_notifications_read(state, actor_id, notification_ids=None, demo=False):
    notices=admin_notifications(state,actor_id,demo=demo)
    ids=set(notification_ids) if notification_ids is not None else None
    for n in notices:
        if (ids is None or n["id"] in ids) and actor_id not in n.setdefault("readBy",[]):
            n["readBy"].append(actor_id)


def validate_notification_backup(state):
    notices=state.get("notifications",[])
    if not isinstance(notices,list) or len(notices)>NOTIFICATION_LIMIT:
        raise ValueError("Invalid notification history.")
    seen=set()
    for n in notices:
        if not isinstance(n,dict) or not all(isinstance(n.get(k),str) for k in
                ("id","at","projectId","projectCode","projectName","kind","targetId","itemName","section","action","detail","actorId","actorName","actorRole")):
            raise ValueError("Invalid notification record.")
        if not n["id"] or n["id"] in seen or n["kind"] not in {"file","document","project"} or n["actorRole"] not in {"admin","employee"}:
            raise ValueError("Invalid notification record.")
        seen.add(n["id"])
        if not isinstance(n.get("readBy"),list) or not all(isinstance(x,str) for x in n["readBy"]):
            raise ValueError("Invalid notification read state.")
        datetime.fromisoformat(n["at"])
    state["notifications"]=notices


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
    if state.get("authMode")=="managed":
        return None
    user = next((u for u in state["users"] if u.get("email") == email.strip().lower() and u["active"] and not u.get("authId")), None)
    return user if user and verify_password(password, user.get("passwordHash","")) else None


def canonical_phone(value,provider=False):
    raw=str(value or "").strip()
    if not re.fullmatch(r"[+0-9() .-]+",raw) or raw.count("+")>1 or ("+" in raw and not raw.startswith("+")):
        raise ValueError("Enter a valid phone number including country code.")
    digits=re.sub(r"\D","",raw)
    if not raw.startswith("+") and not provider and len(digits)==10:
        digits="1"+digits
    if not 8<=len(digits)<=15 or digits.startswith("0") or (not raw.startswith("+") and not provider and (len(digits)!=11 or not digits.startswith("1"))):
        raise ValueError("Enter a valid international phone number (e.g. +16135550100).")
    return "+"+digits


def contact_phone(value):
    try:
        return canonical_phone(value)
    except ValueError:
        return ""


def portal_phone(project):
    """A contact phone only grants access if explicitly confirmed and still matches."""
    number=contact_phone(project.get("phone"))
    return number if number and project.get("clientPortalPhone")==number else ""


def contact_client_projects(state,phone,accessible_only=True,now=None):
    number=contact_phone(phone)
    return [p for p in state["projects"] if number and portal_phone(p)==number and (not accessible_only or client_access_open(p,now))]


def phone_account(state,phone):
    number=contact_phone(phone)
    return next((u for u in state["users"] if number and contact_phone(u.get("phone"))==number),None)


def ensure_contact_portals(state):
    """Migrate old V11 assignments only when the verified account exactly matches the project contact.
    Unconfirmed historical contact numbers do not become authorization automatically.
    """
    if state.get("authMode")!="managed" or state.get("clientPortalMode")=="contact":
        return False
    for u in state["users"]:
        number=contact_phone(u.get("phone"))
        if u.get("role")!="client" or not u.get("authId") or not u.get("active") or not number:
            continue
        for p in state["projects"]:
            if p["id"] in u.get("projectIds",[]) and contact_phone(p.get("phone"))==number and "clientPortalPhone" not in p:
                p["clientPortalPhone"]=number
    state["clientPortalMode"]="contact"
    return True


def set_project_contact_portal(state,project,action,previous=None):
    """Called inside the administrator's project save transaction."""
    number=contact_phone(project.get("phone"))
    if action=="enable":
        if project.get("phone","").strip() and not number:
            raise ValueError("Enter a valid client mobile number with country code, or disable client access.")
        existing=phone_account(state,number)
        if existing and existing["role"]!="client":
            raise ValueError("This phone belongs to a staff account. Use the client's own mobile number or disable client access.")
        project["clientPortalPhone"]=number
    elif action=="disable":
        project["clientPortalPhone"]=""
    elif action=="keep":
        old=portal_phone(previous or {})
        # A changed number must be explicitly confirmed, never silently reauthorized.
        project["clientPortalPhone"]=old if old==number else ""
    else:
        raise ValueError("Choose a valid client access setting.")
    return project["clientPortalPhone"]


def effective_user(state,user):
    if not user:
        return None
    if state.get("clientPortalMode")=="contact" and user["role"]=="client":
        result=dict(user)
        result["projectIds"]=[p["id"] for p in contact_client_projects(state,user.get("phone"))]
        return result
    return user


def phone_login_allowed(state,phone):
    """One phone belongs to one role. A disabled or conflicting account never auto-reactivates."""
    u=phone_account(state,phone)
    if u:
        if not u.get("active") or not u.get("authId") or u["role"] not in {"employee","client"}:
            return False
        if u["role"]=="client" and state.get("clientPortalMode")=="contact":
            return bool(contact_client_projects(state,phone))
        return True
    return state.get("clientPortalMode")=="contact" and bool(contact_client_projects(state,phone))


def can_link_contact_client(state,identity,method):
    if state.get("clientPortalMode")!="contact" or method!="phone" or not identity.get("phoneConfirmed") or not identity.get("otpAuth"):
        return False
    try:
        aid=canonical_auth_id(identity.get("id"))
        number=canonical_phone(identity.get("phone"),provider=True)
    except ValueError:
        return False
    if phone_account(state,number) or any(u.get("authId")==aid for u in state["users"]):
        return False
    return bool(contact_client_projects(state,number))


def link_contact_client(state,identity,method):
    """Only a verified SMS identity for an approved active project may create a local client."""
    if not can_link_contact_client(state,identity,method):
        raise ValueError("Client phone is not authorized.")
    number=canonical_phone(identity["phone"],provider=True)
    projects=contact_client_projects(state,number)
    u={"id":uid(),"name":str(projects[0]["client"])[:150],"role":"client","email":"","phone":number,
       "authId":canonical_auth_id(identity["id"]),"active":True,"isOwner":False,"projectRestricted":True,
       "projectIds":[]}
    state["users"].append(u)
    access_audit(state,u,"Client account activated","Verified project contact by SMS")
    return u["id"]


def canonical_auth_id(value):
    try:
        return str(UUID(str(value)))
    except (ValueError,TypeError,AttributeError) as exc:
        raise ValueError("Enter the user's Supabase Auth UUID.") from exc


def access_audit(state,user,action,detail="",project_id=""):
    state.setdefault("accessAudit",[]).insert(0,{"id":uid(),"at":timestamp(),"actorId":user["id"],
        "actorName":user["name"],"role":user["role"],"action":str(action),
        "detail":str(detail)[:1000],"projectId":project_id})
    state["accessAudit"]=state["accessAudit"][:1000]


def authorize_project(state,user,project_id):
    p=project_by_id(state,project_id)
    if not p:
        raise ValueError("Project unavailable.")
    if user["role"]=="admin":
        return p
    if user["role"]!="employee" or not active(p):
        raise ValueError("You do not have access to change this project.")
    if (state.get("authMode")=="managed" or user.get("projectRestricted")) and project_id not in user.get("projectIds",[]):
        raise ValueError("You are not assigned to this project.")
    return p


def employee_progress(state,project_id,progress,note,actor_id,demo=False):
    user=_file_actor(state,actor_id,{"employee"},demo)
    p=authorize_project(state,user,project_id)
    if not isinstance(progress,int) or not 0<=progress<=100:
        raise ValueError("Enter progress between 0 and 100%.")
    if len(str(note))>1000:
        raise ValueError("Keep the progress note under 1,000 characters.")
    old=p["progress"]
    p["progress"]=progress
    access_audit(state,user,"Project progress updated",f"{old}% → {progress}%. {note}".strip(),project_id)
    event(state,f"{user['name']} updated {p.get('projectCode','Project')} progress to {progress}%")


def employee_task_status(state,project_id,task_id,status,actor_id,demo=False):
    user=_file_actor(state,actor_id,{"employee"},demo)
    p=authorize_project(state,user,project_id)
    task=next((t for t in p["tasks"] if t["id"]==task_id),None)
    if not task or status not in TASK_STATUSES:
        raise ValueError("Invalid scheduled task or status.")
    old=task["status"]
    task["status"]=status
    access_audit(state,user,"Task status updated",f"{task['name']}: {old} → {status}",project_id)
    event(state,f"{user['name']} updated scheduled work · {p.get('projectCode','Project')}")


def managed_user(state,identity,method,require_mfa=True):
    """Authorize only a verified provider identity explicitly linked to a local active account."""
    if not identity.get("id"):
        return None
    u=next((u for u in state.get("users",[]) if u.get("authId")==identity["id"] and u.get("active")),None)
    if not u:
        return None
    if u["role"]=="admin":
        if method!="email" or not identity.get("emailConfirmed") or not identity.get("passwordAuth") or u.get("email","").lower()!=identity.get("email","").lower():
            return None
        if require_mfa and not (identity.get("aal")=="aal2" and identity.get("totpVerified")):
            return None
    elif u["role"] in {"employee","client"}:
        if method!="phone" or not identity.get("phoneConfirmed") or not identity.get("otpAuth") or u.get("phone")!=identity.get("phone"):
            return None
    else:
        return None
    u=effective_user(state,u)
    if u["role"]=="client" and state.get("clientPortalMode")=="contact" and not u["projectIds"]:
        return None
    return u


def is_owner_candidate(identity,method,owner_id,owner_email,require_mfa=True):
    return (method=="email" and identity.get("id")==owner_id and
            identity.get("email","").lower()==owner_email.lower() and identity.get("emailConfirmed") and
            identity.get("passwordAuth") and (not require_mfa or (identity.get("aal")=="aal2" and identity.get("totpVerified"))))


def bootstrap_owner(state,identity,method,owner_id,owner_email):
    if not is_owner_candidate(identity,method,owner_id,owner_email):
        raise ValueError("The configured owner must sign in with verified email, password and authenticator MFA.")
    existing=next((u for u in state["users"] if u.get("isOwner")),None)
    if existing:
        if existing.get("authId")!=owner_id or existing["role"]!="admin" or not existing.get("active"):
            raise ValueError("Workspace owner is already configured. Use the existing owner account.")
        return existing
    linked=next((u for u in state["users"] if u.get("authId")==owner_id),None)
    legacy=next((u for u in state["users"] if u.get("email","").lower()==owner_email.lower()),None)
    u=linked or legacy
    if u:
        if u["role"]!="admin" or not u.get("active") or (u.get("authId") and u["authId"]!=owner_id):
            raise ValueError("The configured owner conflicts with an existing account.")
    else:
        u={"id":uid(),"name":"Company owner","role":"admin","active":True,"projectIds":[]}
        state["users"].append(u)
    state["authMode"]="managed"
    ensure_contact_portals(state)
    u.update(authId=owner_id,email=owner_email.lower(),phone="",isOwner=True,projectRestricted=True)
    u.pop("passwordHash",None)
    access_audit(state,u,"Owner identity connected")
    return u


def validate_assignments(state,role,project_ids,allow_empty=False):
    ids=list(dict.fromkeys(project_ids))
    if role=="admin":
        return []
    if (not ids and not allow_empty) or any(not project_by_id(state,x) for x in ids):
        raise ValueError("Select at least one valid project assignment.")
    return ids


def register_managed_user(state,actor_id,name,role,identity,project_ids,legacy_id=None):
    actor=_file_actor(state,actor_id,{"admin"})
    if role not in {"admin","employee","client"} or not str(name).strip() or len(str(name))>150:
        raise ValueError("Enter a valid name and role.")
    if role=="admin" and not actor.get("isOwner"):
        raise ValueError("Only the company owner can add administrators.")
    aid=canonical_auth_id(identity.get("id"))
    email=str(identity.get("email") or "").strip().lower()
    phone=str(identity.get("phone") or "")
    if role=="admin":
        if not email or not identity.get("emailConfirmed"):
            raise ValueError("Verify the administrator's email in Supabase before linking.")
        phone=""
    else:
        phone=canonical_phone(phone,provider=True)
        email=""
    if state.get("clientPortalMode")=="contact":
        if role=="client":
            raise ValueError("Clients are activated from the approved project contact phone, not through Add user.")
        if role=="employee" and contact_client_projects(state,phone,accessible_only=False):
            raise ValueError("This phone is assigned to a client portal. Use a distinct employee mobile number.")
    assignments=validate_assignments(state,role,project_ids)
    legacy=next((u for u in state["users"] if u["id"]==legacy_id),None) if legacy_id else None
    if legacy_id and (not legacy or legacy.get("authId") or legacy["role"]!=role or legacy.get("isOwner")):
        raise ValueError("The selected legacy account cannot be linked.")
    for u in state["users"]:
        if legacy and u["id"]==legacy["id"]:
            continue
        if u.get("authId")==aid or (email and u.get("email","").lower()==email) or (phone and u.get("phone")==phone):
            raise ValueError("That identity is already registered. Edit its existing account.")
    u=legacy if legacy else {"id":uid(),"active":True}
    u.update(name=str(name).strip(),role=role,email=email,phone=phone,authId=aid,
             projectIds=assignments,projectRestricted=True,isOwner=False)
    u.pop("passwordHash",None)
    if not legacy:
        state["users"].append(u)
    access_audit(state,actor,"Account linked",f"{u['name']} ({role})")
    return u["id"]


def update_managed_user(state,actor_id,target_id,name,project_ids,enabled):
    actor=_file_actor(state,actor_id,{"admin"})
    u=next((u for u in state["users"] if u["id"]==target_id and u.get("authId")),None)
    if not u or u.get("isOwner") or (u["role"]=="admin" and not actor.get("isOwner")) or u["id"]==actor_id:
        raise ValueError("You cannot change this account.")
    if not str(name).strip() or len(str(name))>150:
        raise ValueError("Enter a valid user name.")
    if u["role"]=="client" and state.get("clientPortalMode")=="contact":
        u["projectIds"]=[]  # Permission comes from confirmed project contacts, not this account record.
    else:
        u["projectIds"]=validate_assignments(state,u["role"],project_ids,allow_empty=True)
    u["name"]=str(name).strip()
    u["active"]=bool(enabled)
    access_audit(state,actor,"Account access updated",f"{u['name']} · {'Active' if enabled else 'Disabled'} · {len(u['projectIds'])} project assignment(s)")


def import_business_backup(state,content,actor_id):
    """First-time, owner-only import. Never import identities or replace live projects."""
    actor=_file_actor(state,actor_id,{"admin"})
    if not actor.get("isOwner") or state.get("authMode")!="managed":
        raise ValueError("Only the verified workspace owner can import business records.")
    if state["projects"] or state["docs"]:
        raise ValueError("Import is available only for an empty managed workspace.")
    source=restore_demo_backup(content)
    for key in ("company","projects","docs","counters","projectCounters","contractTemplate","events","notifications"):
        state[key]=deepcopy(source[key])
    for p in state["projects"]:
        p.pop("clientPortalPhone",None)
    access_audit(state,actor,"Business records imported",f"{len(state['projects'])} projects and {len(state['docs'])} commercial documents")
    return len(state["projects"])


def encoded_state(state):
    raw = json.dumps(state, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    if len(raw.encode()) > WORKSPACE_MAX:
        raise ValueError("Workspace storage limit reached. Back up the database and migrate large files to object storage.")
    return raw



def restore_demo_backup(content):
    """Restore a v1/v2 JSON workspace export into demo mode only."""
    if len(content) > WORKSPACE_MAX:
        raise ValueError("Backup exceeds the workspace size limit.")
    try:
        state = json.loads(content)
    except (ValueError, UnicodeDecodeError, TypeError) as exc:
        raise ValueError("Choose a valid Stoneway JSON workspace export.") from exc
    if not isinstance(state, dict) or state.get("schema") != 1:
        raise ValueError("Unsupported Stoneway workspace backup.")
    try:
        for key in ("projects", "docs", "events"):
            if not isinstance(state[key], list):
                raise ValueError("Invalid backup records.")
        if not isinstance(state["company"], dict) or not isinstance(state["counters"], dict):
            raise ValueError("Invalid company or number counters.")
        for key in ("name", "phone", "email", "hst", "address", "payment"):
            if key not in state["company"] or not isinstance(state["company"][key], str):
                raise ValueError("Invalid company information.")
        ids=set()
        for p in state["projects"]:
            if not isinstance(p, dict) or not p["id"] or p["id"] in ids or p["status"] not in PROJECT_STATUSES:
                raise ValueError("Invalid or duplicate project record.")
            ids.add(p["id"])
            for key in ("name","client","address","email","phone","category","start","end","team","description"):
                if not isinstance(p[key],str):raise ValueError("Invalid project data.")
            if p["category"] not in CATEGORIES or not 0<=int(p["progress"])<=100:
                raise ValueError("Invalid project progress or category.")
            date.fromisoformat(p["start"]);date.fromisoformat(p["end"])
            if not isinstance(p["tasks"],list) or not isinstance(p["files"],list):raise ValueError("Invalid project attachments.")
            for t in p["tasks"]:
                if t["status"] not in TASK_STATUSES:raise ValueError("Invalid project task.")
                for key in ("id","name","start","end","assignee"):
                    if not isinstance(t[key],str):raise ValueError("Invalid task data.")
                date.fromisoformat(t["start"]);date.fromisoformat(t["end"])
            for f in p["files"]:
                section=file_section(f)
                if section not in {"media","documents"} or not f["id"] or not isinstance(f.get("shared"),bool):
                    raise ValueError("Invalid file format.")
                if file_approval(f) not in {"Pending","Approved","Rejected"} or (file_approval(f)!="Approved" and f.get("shared")):
                    raise ValueError("Invalid file approval or sharing status.")
                contents=base64.b64decode(f["content"],validate=True)
                if not contents or len(contents)>FILE_MAX:
                    raise ValueError("Invalid file attachment size.")
                for key in ("name","category","date"):
                    if not isinstance(f[key],str):raise ValueError("Invalid file data.")
                if section=="media" and f["mime"] not in FILE_TYPES:
                    raise ValueError("Invalid media file type.")
                if section=="documents" and (f["mime"]!=validate_project_document(document_filename(f["name"]),contents) or f["category"] not in DOCUMENT_CATEGORIES):
                    raise ValueError("Invalid uploaded document details.")
        docids=set();numbers=set()
        for d in state["docs"]:
            if d["id"] in docids or d["number"] in numbers or d["projectId"] not in ids or d["type"] not in DOC_TYPES or not d["versions"]:
                raise ValueError("Invalid or duplicate commercial record.")
            docids.add(d["id"]);numbers.add(d["number"])
            expected={"Quote":{"Draft","Sent","Accepted"},"Contract":{"Draft","Signed"},"Invoice":{"Draft","Issued"}}[d["type"]]
            if d["status"] not in expected or not isinstance(d["payments"],list):
                raise ValueError("Invalid document status or payments.")
            for v in d["versions"]:
                validate_version(v)
                if d["type"]=="Contract" and v.get("contractDetails") is not None:
                    validate_contract_details(v["contractDetails"],v)
            if paid(d)>calc(latest(d))["total"]:
                raise ValueError("Payments exceed document total.")
            if any(cents(x["amount"])<=0 for x in d["payments"]):
                raise ValueError("Invalid payment amount.")
            n=int(d["number"].split("-")[-1])
            state["counters"][d["type"]]=max(int(state["counters"][d["type"]]),n)
        if "contractTemplate" in state:
            validate_contract_terms(state["contractTemplate"])
        else:state["contractTemplate"]=deepcopy(DEFAULT_CONTRACT_TERMS)
        ensure_contract_template(state)
        validate_notification_backup(state)
        state["users"]=[]  # exports never contain credentials
        state.pop("authMode",None)
        ensure_project_codes(state)
        state["revision"]=int(state.get("revision",0))+1
        encoded_state(state)
    except (KeyError, TypeError, AttributeError, IndexError, OverflowError) as exc:
        raise ValueError("The backup is missing required Stoneway fields.") from exc
    return state


class Store:
    """Single-workspace transaction store. PostgreSQL is optional; use a durable DB for shared cloud mode."""
    def __init__(self, database_url="", sqlite_path="data/stoneway.sqlite3"):
        self.url = database_url
        self.path = sqlite_path
        self.pg = bool(database_url)
        self.table = "public.stoneway_workspace" if self.pg else "stoneway_workspace"
        if not self.pg:
            Path(sqlite_path).parent.mkdir(parents=True, exist_ok=True)

    def connect(self):
        if self.pg:
            import psycopg
            return psycopg.connect(self.url, connect_timeout=10)
        return sqlite3.connect(self.path, timeout=10)

    def initialize(self, first_admin_email, first_admin_password, sample=False):
        with self.connect() as con:
            con.execute(f"CREATE TABLE IF NOT EXISTS {self.table} (id INTEGER PRIMARY KEY, revision INTEGER NOT NULL, payload TEXT NOT NULL)")
            row = con.execute(f"SELECT id FROM {self.table} WHERE id=1").fetchone()
            if row:
                return
            s = seed() if sample else blank()
            add_user(s, "Stoneway Administrator", first_admin_email, first_admin_password, "admin")
            param = "%s" if self.pg else "?"
            con.execute(f"INSERT INTO {self.table}(id,revision,payload) VALUES (1,0,{param}) ON CONFLICT(id) DO NOTHING", (encoded_state(s),))

    def initialize_managed(self):
        """Preserve the workspace; server-only DB access and no direct Data API access."""
        if not self.pg:
            raise ValueError("Secure mode requires a durable PostgreSQL DATABASE_URL.")
        with self.connect() as con:
            con.execute("CREATE TABLE IF NOT EXISTS public.stoneway_workspace (id INTEGER PRIMARY KEY, revision INTEGER NOT NULL, payload TEXT NOT NULL)")
            con.execute("ALTER TABLE public.stoneway_workspace ENABLE ROW LEVEL SECURITY")
            con.execute("REVOKE ALL ON TABLE public.stoneway_workspace FROM PUBLIC")
            for role in ("anon","authenticated","service_role"):
                if con.execute("SELECT 1 FROM pg_roles WHERE rolname=%s",(role,)).fetchone():
                    con.execute(f"REVOKE ALL ON TABLE public.stoneway_workspace FROM {role}")
                    if con.execute("SELECT has_table_privilege(%s,'public.stoneway_workspace','SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')",(role,)).fetchone()[0]:
                        raise RuntimeError("An API role still has database privileges; remove inherited grants before enabling secure mode.")
            row=con.execute("SELECT revision,payload FROM public.stoneway_workspace WHERE id=1 FOR UPDATE").fetchone()
            if not row:
                value=blank();value["authMode"]="managed";value["clientPortalMode"]="contact"
                con.execute("INSERT INTO public.stoneway_workspace(id,revision,payload) VALUES (1,0,%s) ON CONFLICT(id) DO NOTHING",(encoded_state(value),))
            # For an existing legacy workspace, the secure marker is written
            # atomically only after the configured owner completes MFA.

    def current_revision(self):
        with self.connect() as con:
            row=con.execute(f"SELECT revision FROM {self.table} WHERE id=1").fetchone()
            if not row:
                raise RuntimeError("Workspace has not been initialized.")
            return int(row[0])

    def load(self):
        with self.connect() as con:
            r = con.execute(f"SELECT payload FROM {self.table} WHERE id=1").fetchone()
        if not r:
            raise RuntimeError("Workspace has not been initialized.")
        return json.loads(r[0])

    def load_with_project_codes(self):
        for _ in range(5):
            state = self.load()
            changed=ensure_project_codes(state)
            if ensure_contact_portals(state):
                changed=True
            if ensure_contract_template(state):
                changed=True
            if not changed:
                return state
            try:
                return self.save(state, state["revision"])
            except ValueError as exc:
                if "Another administrator updated" not in str(exc):
                    raise
        raise ValueError("Another administrator is updating project IDs. Refresh and try again.")

    def save(self, new_state, expected_revision):
        state = deepcopy(new_state)
        ensure_project_codes(state)
        state["revision"] = expected_revision + 1
        raw = encoded_state(state)
        param = "%s" if self.pg else "?"
        with self.connect() as con:
            result = con.execute(f"UPDATE {self.table} SET revision={param}, payload={param} WHERE id=1 AND revision={param}",
                                 (state["revision"], raw, expected_revision))
            if result.rowcount != 1:
                raise ValueError("Another administrator updated the workspace. Refresh your data and try again.")
        return state
