"""Stoneway Operations — Streamlit entrypoint."""
from __future__ import annotations

import base64
import copy
import json
import os
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

APP_RELEASE = "11.3"

_logo_asset=Path(__file__).resolve().with_name("stoneway_logo.jpg")
st.set_page_config(page_title="Stoneway Operations", page_icon=str(_logo_asset) if _logo_asset.is_file() else "🌿", layout="wide", initial_sidebar_state="expanded")


def deployment_mismatch(filename):
    # Stop before reading or changing workspace data if the code bundle is mixed.
    st.error(f"Stoneway V{APP_RELEASE}: incompatible or missing {filename}.")
    st.write("Upload app.py, stoneway_data.py and documents.py from the V11.3 update ZIP to the root of your V11.2 repository. Retain V11.2 managed_auth.py and stoneway_logo.jpg, and V11.0 requirements.txt. Do not upload the ZIP itself or create an extra folder.")
    st.write("After Streamlit finishes updating, reboot the app if the message remains. If using demo mode, export your workspace backup before rebooting when possible.")
    st.stop()


try:
    import stoneway_data as M
except ModuleNotFoundError as exc:
    if exc.name != "stoneway_data":
        raise
    deployment_mismatch("stoneway_data.py")

if getattr(M,"STONEWAY_RELEASE",None)!=APP_RELEASE or not all(
        callable(getattr(M,name,None)) for name in ("editor_work","grouped_work","line_amount","task_amount","deposit_amount","normalize_deposit")) or not getattr(M,"WORK_UNITS",None):
    deployment_mismatch("stoneway_data.py")

try:
    import documents as D
except ModuleNotFoundError as exc:
    if exc.name != "documents":
        raise
    deployment_mismatch("documents.py")
except ImportError:
    deployment_mismatch("documents.py")

if getattr(D,"STONEWAY_RELEASE",None)!=APP_RELEASE or not all(
        callable(getattr(D,name,None)) for name in ("html_preview","pdf_bytes","pretty_date","logo_bytes","logo_html")) or not getattr(D,"TITLE",None):
    deployment_mismatch("documents.py")

if not D.LOGO_PATH.is_file():
    deployment_mismatch("stoneway_logo.jpg")
html_preview,pdf_bytes,TITLE,pretty_date=D.html_preview,D.pdf_bytes,D.TITLE,D.pretty_date
try:
    import managed_auth as A
except ModuleNotFoundError as exc:
    if exc.name!="managed_auth":
        raise
    deployment_mismatch("managed_auth.py")
if getattr(A,"STONEWAY_RELEASE",None)!="11.2":
    deployment_mismatch("managed_auth.py")


st.markdown("""<style>
[data-testid="stSidebar"]{background:#203c2a!important}
[data-testid="stSidebar"] *, [data-testid="stSidebar"] label{color:#e8f0e9!important}
[data-testid="stSidebar"] [data-baseweb="select"] *,[data-testid="stSidebar"] input{color:#243a2d!important}
[data-testid="stSidebar"] button,[data-testid="stSidebar"] button *{color:#163c24!important}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"]{color:#b6cdb9!important}
[data-testid="stSidebar"] h2{letter-spacing:-.6px;margin-bottom:0}
.block-container{max-width:1500px;padding-top:2rem;padding-bottom:3rem}
[data-testid="stMetric"]{border:1px solid #dce6dc;border-radius:12px;background:white;padding:15px 17px}
[data-testid="stMetricValue"]{font-weight:750;letter-spacing:-.5px}
.sw-overline{font-weight:700;color:#3b7747;text-transform:uppercase;letter-spacing:.07em;font-size:.79rem;margin-bottom:4px}
.sw-blue-title{background:#226eae;color:#fff;padding:5px 8px;border:1px solid #5d6670;font-size:13px;font-weight:650;line-height:1.25}
.sw-edit-header{background:#226eae;color:#fff;padding:7px 9px;border-radius:3px;font-weight:650;font-size:13px;margin-bottom:8px}
.sw-paper{font-family:Arial,Helvetica,sans-serif;color:#15212a;font-size:13px;background:white;border:1px solid #ccd8ce;border-radius:3px;max-width:850px;margin:0 auto 15px;padding:24px;box-shadow:0 3px 12px #173c2010;box-sizing:border-box}
.sw-paper-heading{display:flex;align-items:baseline;justify-content:space-between;gap:14px;padding-bottom:7px;border-bottom:2px solid #17222a;margin-bottom:12px;font-size:16px}
.sw-paper-heading strong{white-space:nowrap;font-size:20px}
.sw-paper-top{display:grid;grid-template-columns:1fr 1.15fr;gap:22px;align-items:center;margin-bottom:14px}
.sw-paper .sw-doc-table{width:100%;table-layout:fixed;border-collapse:collapse;font-size:12.4px;margin:0;border:1px solid #5d6670}
.sw-paper .sw-doc-table th,.sw-paper .sw-doc-table td{border:1px solid #5d6670;padding:4px 6px;color:#15212a;overflow-wrap:anywhere;vertical-align:middle;line-height:1.35}
.sw-paper .sw-doc-table th{width:37%;background:#226eae;color:#fff;font-weight:600;text-align:left}
.sw-paper .sw-doc-table.recipient td{background:#f0f6fb}
.sw-recipient{font-size:12px;font-weight:700;margin:12px 0 3px}
.sw-wordmark{text-align:center;min-width:0}
.sw-brand-logo{display:block;width:100%;height:auto;max-width:440px;object-fit:contain;margin:0 auto}
.sw-paper .sw-items th,.sw-paper .sw-items td{padding:7px 6px;vertical-align:top;white-space:pre-wrap}
.sw-paper .sw-items th:first-child{width:52%}.sw-paper .sw-items th:nth-child(2){width:10%}.sw-paper .sw-items th:nth-child(3),.sw-paper .sw-items th:nth-child(4){width:19%}
.sw-paper .sw-items th:not(:first-child),.sw-paper .sw-items td.num{text-align:right;white-space:nowrap}
.sw-paper .sw-items .blank td{height:20px;padding:0 6px}
.sw-paper .sw-items.sw-grouped th:first-child{width:8%}.sw-paper .sw-items.sw-grouped th:nth-child(2){width:44%;text-align:left}.sw-paper .sw-items.sw-grouped th:nth-child(3){width:15%}.sw-paper .sw-items.sw-grouped th:nth-child(4){width:16%}.sw-paper .sw-items.sw-grouped th:nth-child(5){width:17%}
.sw-paper .sw-items.sw-grouped .sw-task-row td{background:#e7f1fb;font-weight:700;color:#226eae}
.sw-paper .sw-items.sw-grouped .sw-subtask-row td:nth-child(2){padding-left:13px}
.sw-paper .sw-items.sw-grouped .sw-unit{font-size:.86em;white-space:normal;color:#495664}
.sw-paper .sw-items.sw-grouped td.num{white-space:normal}
.sw-paper-summary{display:grid;grid-template-columns:1.4fr 1fr;gap:15px;margin:13px 0;align-items:start}
.sw-paper .sw-note{white-space:pre-wrap;min-height:80px;border:1px solid #5d6670;padding:7px;margin-top:3px;font-size:12px}
.sw-paper .totals th{width:54%}.sw-paper .totals td{text-align:right;white-space:nowrap}.sw-paper .totals tr:last-child td{font-weight:750;background:#e9f3fc}
.sw-paper-foot{display:grid;grid-template-columns:1fr 1fr;gap:0}.sw-paper .foot th{background:white;color:#19252b;font-weight:500}
.sw-paper.sw-agreement{margin-top:18px}.sw-agreement-reference{font-size:12px;line-height:1.48;margin:10px 0 13px;padding-bottom:9px;border-bottom:1px solid #d7e1e8;font-weight:600}
.sw-clause{margin:10px 0}.sw-clause strong,.sw-agreement-accept>strong{color:#226eae;font-size:13px}.sw-clause p,.sw-agreement-accept p{font-size:12.6px;line-height:1.47;margin:3px 0 0;white-space:pre-wrap;overflow-wrap:anywhere}
.sw-agreement-accept{margin-top:17px}.sw-signature-grid{display:grid;grid-template-columns:1fr 1fr;gap:13px;margin-top:12px}.sw-sign-block{border:1px solid #5d6670;min-width:0}.sw-sign-block .sw-blue-title{border:0}.sw-sign-name{padding:9px 9px;min-height:52px;font-size:12px;overflow-wrap:anywhere}.sw-sign-line,.sw-date-line{border-top:1px solid #5d6670;min-height:42px;padding:25px 9px 5px;font-size:11px;color:#27333b}.sw-date-line{min-height:36px;padding-top:20px}
.sw-sign{display:grid;grid-template-columns:1fr 1fr;gap:25px;margin-top:35px;font-size:12px}.sw-sign span{border-top:1px solid #5d6670;padding-top:6px}
@media(max-width:650px){.sw-paper{padding:12px}.sw-paper-heading{font-size:12px}.sw-paper-heading strong{font-size:14px}.sw-paper-top{grid-template-columns:1fr}.sw-wordmark{grid-row:1}.sw-paper-summary,.sw-paper-foot,.sw-signature-grid{grid-template-columns:1fr;gap:8px}.sw-paper .sw-doc-table th,.sw-paper .sw-doc-table td{font-size:10px;padding:3px}}
</style>""", unsafe_allow_html=True)

SS = st.session_state


def project_label(project):
    if not project:
        return "Unavailable project"
    code=project.get("projectCode")
    return f"{code} · {project['name']}" if code else project["name"]


def setting(name, default=""):
    try:
        return st.secrets.get(name, os.environ.get(name, default))
    except (FileNotFoundError, KeyError):
        return os.environ.get(name, default)


MODE = str(setting("STONEWAY_MODE", "demo")).lower()
MANAGED = MODE == "secure"
SHARED = MODE in {"shared","secure"}
if MODE not in {"demo","shared","secure"}:
    st.error("Invalid STONEWAY_MODE. Use demo, shared (legacy pilot), or secure.")
    st.stop()
store = None
AUTH=None
if MANAGED:
    try:
        database_url=str(setting("DATABASE_URL"))
        if not database_url:
            raise ValueError("Secure mode requires PostgreSQL.")
        from psycopg.conninfo import conninfo_to_dict
        if conninfo_to_dict(database_url).get("sslmode") not in {"require","verify-ca","verify-full"}:
            raise ValueError("Use a TLS-enabled database URL.")
        owner_id=M.canonical_auth_id(setting("STONEWAY_OWNER_UID"))
        owner_email=str(setting("STONEWAY_OWNER_EMAIL")).strip().lower()
        if not owner_email or "@" not in owner_email:
            raise ValueError("Configure owner email.")
        AUTH=A.ManagedAuth(setting("SUPABASE_URL"),setting("SUPABASE_PUBLISHABLE_KEY"),setting("SUPABASE_SECRET_KEY"))
        store=M.Store(database_url)
        if not SS.get("sw_database_ready"):
            store.initialize_managed()
            SS["sw_database_ready"]=True
        raw_state=store.load_with_project_codes()
    except Exception:
        st.error("Secure mode could not initialize. Check the V11 setup guide, Streamlit Secrets, database TLS and table-owner privileges. No demo fallback is allowed.")
        st.stop()
    raw_state,current_user=A.managed_sign_in(store,raw_state,AUTH,owner_id,owner_email)
    role=current_user["role"]
    user_name=current_user["name"]
    allowed_ids=current_user.get("projectIds",[])
elif SHARED:
    try:
        store = M.Store(str(setting("DATABASE_URL", "")), str(setting("STONEWAY_SQLITE_PATH", "data/stoneway.sqlite3")))
        store.initialize(str(setting("STONEWAY_ADMIN_EMAIL")), str(setting("STONEWAY_ADMIN_PASSWORD")),
                         str(setting("STONEWAY_SEED_DEMO", "0")) == "1")
        raw_state = store.load_with_project_codes()
    except Exception:
        st.error("Shared mode could not initialize. Verify the database connection and administrator email/password in Streamlit Secrets. A new workspace requires a password of at least 12 characters.")
        st.stop()
    if raw_state.get("authMode")=="managed":
        st.error("This workspace uses managed authentication. Set STONEWAY_MODE to secure; legacy sign-in is disabled.")
        st.stop()
    current_user = next((u for u in raw_state["users"] if u["id"] == SS.get("user_id") and u["active"]), None)
    if not current_user:
        st.image(D.logo_bytes(),width=320)
        st.markdown("### Stoneway Operations")
        st.header("Sign in")
        st.caption("Employee, administrator and assigned client access.")
        if time.time() < SS.get("login_lock_until", 0):
            st.error("Too many attempts. Try again later.")
            st.stop()
        with st.form("login", clear_on_submit=True):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Sign in", type="primary")
        if submitted:
            user = M.authenticate(raw_state, email, password)
            if user:
                SS["user_id"] = user["id"]
                SS["login_attempts"] = 0
                SS["nav_epoch"] = SS.get("nav_epoch", 0) + 1
                st.rerun()
            else:
                SS["login_attempts"] = SS.get("login_attempts", 0) + 1
                if SS["login_attempts"] >= 6:
                    SS["login_lock_until"] = time.time() + 300
                    SS["login_attempts"] = 0
                st.error("Invalid email or password.")
        st.stop()
    role = current_user["role"]
    user_name = current_user["name"]
    allowed_ids = current_user.get("projectIds", [])
else:
    if "demo_workspace" not in SS:
        SS["demo_workspace"] = M.seed()
    raw_state = SS["demo_workspace"]
    migrated=copy.deepcopy(raw_state)
    try:
        changed=M.ensure_project_codes(migrated)
        if M.ensure_contract_template(migrated):
            changed=True
        if changed:
            migrated["revision"] += 1
            M.encoded_state(migrated)
            SS["demo_workspace"]=migrated
            raw_state=migrated
    except ValueError as exc:
        st.error(str(exc))
        st.stop()
    current_user = None
    role = st.sidebar.selectbox("Preview role", ["admin", "employee", "client"],
                                format_func=lambda r: {"admin": "Administrator", "employee": "Employee", "client": "Client preview"}[r],
                                key="demo_role")
    user_name = "Stoneway Team" if role != "client" else "Client preview"
    allowed_ids = []
    if role == "client" and raw_state["projects"]:
        chosen = st.sidebar.selectbox("Preview client project", [p["id"] for p in raw_state["projects"]],
                                      format_func=lambda pid: project_label(M.project_by_id(raw_state,pid)))
        allowed_ids = [chosen]

actor_id = current_user["id"] if SHARED else f"demo-{role}"
data = M.scoped(raw_state, role, allowed_ids, actor_id=actor_id)
admin = role == "admin"
employee = role == "employee"
client = role == "client"


def _commit(mutator, message="Saved.",notify_changes=True):
    try:
        new = copy.deepcopy(raw_state)
        result = mutator(new)
        if notify_changes:
            M.record_document_notifications(raw_state,new,actor_id,demo=not SHARED)
        if SHARED:
            store.save(new, raw_state["revision"])
        else:
            M.encoded_state(new)
            new["revision"] += 1
            SS["demo_workspace"] = new
        SS["flash"] = message
        return True, result
    except (ValueError, RuntimeError) as exc:
        st.error(str(exc))
        return False, None
    except Exception:
        st.error("Unable to save. Check database availability and refresh before retrying.")
        return False, None


def write(mutator, message="Saved."):
    if not admin:
        st.error("Administrator access required.")
        return False, None
    return _commit(mutator,message)


def upload_files(project_id, batch, category, shared, section):
    if not (admin or employee):
        st.error("Only administrators and employees can upload project files.")
        return False,None
    def save_files(state):
        for upload in batch:
            M.upload_project_file(state,project_id,upload.name,upload.type,upload.getvalue(),
                                  category,shared if admin else False,section,actor_id,demo=not SHARED)
    message=f"{len(batch)} file(s) submitted for administrator approval." if employee else f"{len(batch)} file(s) uploaded."
    return _commit(save_files,message)


def go(page, **values):
    SS["page"] = page
    SS["nav_epoch"] = SS.get("nav_epoch", 0) + 1
    for key,val in values.items():
        SS[key] = val
    st.rerun()


def success_rerun(ok):
    if ok:
        st.rerun()


def date_value(raw=None):
    try:
        return date.fromisoformat(raw)
    except (TypeError, ValueError):
        return date.today()


def header(title, desc):
    st.title(title)
    st.caption(desc)


def table(rows, columns=None):
    st.dataframe(pd.DataFrame(rows, columns=columns), width="stretch", hide_index=True)


def all_tasks(projects):
    rows = []
    for p in projects:
        for task in p["tasks"]:
            rows.append({"Project ID": p.get("projectCode","—"), "Project": p["name"], "Task": task["name"], "Start": task["start"],
                         "Finish": task["end"], **({"Assigned":task.get("assignee","")} if not client else {}),
                         "Status":task["status"]})
    return sorted(rows, key=lambda r:r["Start"])


def doc_rows(docs):
    return [{"Project ID": d.get("projectCode","—"), "Document": d["number"], "Client": M.latest(d)["client"], "Project": M.latest(d)["title"],
             "Revision": d.get("currentRevision", len(d["versions"])), "Status": M.doc_status(d),
             "Total": M.money(M.calc(M.latest(d))["total"])} for d in docs]


def open_doc(doc_id):
    document = M.doc_by_id(data, doc_id)
    if not document:
        st.error("Document unavailable.")
        return
    if client:
        SS["client_doc"] = doc_id
        st.rerun()
    else:
        go({"Quote":"Quotes","Contract":"Contracts","Invoice":"Invoices"}[document["type"]], selected_doc=doc_id, editing=None)


def new_quote(project_id=None):
    if project_id:
        existing=M.project_quotes(raw_state,project_id)
        if len(existing)==1:
            open_doc(existing[0]["id"])
            return
        if existing:
            go("Quotes",editing=None,selected_doc=existing[0]["id"])
            return
    go("Quotes", editing={"kind":"Quote","id":None,"project":project_id}, editor_nonce=M.uid())

# Side navigation
st.sidebar.image(D.logo_bytes(),width="stretch")
st.sidebar.caption(f"Operations · V{APP_RELEASE}")
if not SHARED:
    st.sidebar.info("Demo · Sample data only")
else:
    st.sidebar.caption(f"{user_name} · {'Owner' if MANAGED and current_user.get('isOwner') else role.title()}")
    if not MANAGED: st.sidebar.warning("Legacy pilot login — migrate to secure mode.")
pages = (["Overview"] if not client else []) + ["Projects","Schedule"] + (["Notifications","File approvals","Quotes","Contracts","Invoices","Payments","Users & Access","Company settings"] if admin else [])
stored_page = SS.get("page", pages[0])
if stored_page not in pages:
    stored_page = pages[0]
nav_key = f"nav_{role}_{SS.get('nav_epoch',0)}"
page = st.sidebar.radio("Workspace", pages, index=pages.index(stored_page), label_visibility="collapsed", key=nav_key)
if page != stored_page:
    SS["editing"] = None
SS["page"] = page


@st.fragment(run_every="15s" if SHARED else None)
def notification_badge():
    """Poll only the revision unless a workspace change has occurred."""
    if not admin:
        return
    cache_key=f"notification_summary_{actor_id}"
    cached=SS.get(cache_key)
    try:
        revision=store.current_revision() if SHARED else raw_state["revision"]
        if not SHARED or cached is None or cached["revision"]!=revision:
            source=store.load() if SHARED and revision!=raw_state["revision"] else raw_state
            unread=M.admin_notifications(source,actor_id,demo=not SHARED,unread_only=True)
            current={"revision":source["revision"],"unread":[n["id"] for n in unread],
                     "pending":len(M.pending_project_files(source))}
            if cached is not None:
                new_count=len(set(current["unread"])-set(cached["unread"]))
                if new_count:
                    st.toast(f"{new_count} new document notification"+("s" if new_count!=1 else "")+".",icon="🔔")
            SS[cache_key]=current
            cached=current
        if SHARED and page=="Notifications" and cached["revision"]!=raw_state["revision"]:
            st.rerun()
    except Exception:
        st.caption("Notification refresh unavailable. Use Refresh workspace.")
    if cached is None:
        return
    if st.button(f"🔔 Notifications ({len(cached['unread'])})",key="notification_inbox_button",width="stretch"):
        go("Notifications",editing=None)
    st.caption(f"Files awaiting approval: {cached['pending']}")


@st.fragment(run_every="15s" if MANAGED else None)
def access_guard():
    if not MANAGED:
        return
    if time.time()-SS.get("sw_activity",0)>30*60 or time.time()-SS.get("sw_started",0)>12*3600:
        A.clear_auth(AUTH,SS);st.rerun()
    try:
        # A time-based grace period can expire with no database write.
        if client and any(not M.client_access_open(p) for p in data["projects"]):
            st.rerun()
        if store.current_revision()!=raw_state["revision"]:
            fresh=store.load()
            user=M.effective_user(fresh,next((u for u in fresh["users"] if u["id"]==actor_id),None))
            fields=("active","role","authId","email","phone","projectIds","isOwner")
            if not user or any(user.get(k)!=current_user.get(k) for k in fields):
                st.rerun()
            # Re-scope when an assigned project is closed or reopened.
            old_visible={p["id"] for p in data["projects"]}
            if not admin and old_visible!={p["id"] for p in fresh["projects"] if p["id"] in user.get("projectIds",[]) and (M.client_access_open(p) if client else M.active(p))}:
                st.rerun()
    except Exception:
        st.rerun()

if MANAGED:
    with st.sidebar:
        access_guard()
if admin:
    with st.sidebar:
        notification_badge()
if SHARED:
    st.sidebar.caption("Click refresh to see recent team updates.")
    if st.sidebar.button("Refresh workspace"):
        st.rerun()
    if st.sidebar.button("Sign out"):
        if MANAGED:
            A.clear_auth(AUTH,SS)
        else:
            SS.pop("user_id", None)
            SS.pop("editing", None)
        st.rerun()
if SS.get("flash"):
    st.toast(SS.pop("flash"))

# Dashboard
def overview():
    header("Good day, Stoneway", "Your project portfolio and operational priorities.")
    projects,docs=data["projects"],data["docs"]
    active_projects=[p for p in projects if M.active(p)]
    tasks=[t for t in all_tasks(active_projects) if t["Status"]!="Done"]
    invoices=[d for d in docs if d["type"]=="Invoice" and d["status"]=="Issued"]
    open_quotes=[d for d in docs if d["type"]=="Quote" and d["status"] in {"Draft","Sent"}]
    cols=st.columns(4)
    cols[0].metric("Active projects",len(active_projects))
    cols[1].metric("Scheduled work",len(tasks))
    if admin:
        cols[2].metric("Open quotes",len(open_quotes))
        cols[3].metric("Outstanding invoices",M.money(sum(M.balance(d) for d in invoices)))
    else:
        cols[2].metric("In progress",sum(p["status"]=="In progress" for p in projects))
        cols[3].metric("Completed",sum(p["status"]=="Completed" for p in projects))
    if admin:
        c,d,a=st.columns(3)
        if c.button("＋ New project",type="primary",width="stretch"):
            go("Projects", project_form=True, selected_project=None)
        if d.button("＋ New quote",width="stretch",disabled=not M.projects_without_quotes(raw_state),help="Only projects without a quotation can receive a new quote number."):
            new_quote()
        if a.button(f"Review files ({len(M.pending_project_files(raw_state))})",width="stretch"):
            go("File approvals")
    left,right=st.columns([1.4,1])
    with left:
        st.subheader("Project progress")
        if not projects:
            st.info("Create your first project to begin.")
        for p in projects:
            with st.container(border=True):
                a,b=st.columns([3,1])
                a.markdown(f"**{p['name']}**")
                a.caption(p.get("projectCode",""))
                b.caption(p["status"])
                st.caption(f"{p['client']} · {p['category']}")
                st.progress(p["progress"]/100,text=f"{p['progress']}% complete")
                if st.button("Open project",key=f"overview_{p['id']}"):
                    go("Projects",selected_project=p["id"],project_form=False)
    with right:
        st.subheader("Upcoming work")
        if tasks:
            table(tasks[:7])
        else:
            st.info("No upcoming tasks.")
    if admin:
        st.subheader("Recent documents")
        if docs:
            table(doc_rows(sorted(docs,key=lambda d:M.latest(d)["createdAt"],reverse=True)[:8]))
        else:
            st.info("No quotes, contracts or invoices created yet.")


def project_editor(old=None):
    p=old or {"name":"","client":"","address":"","email":"","phone":"","category":"Landscaping",
              "start":M.today(),"end":M.today(30),"status":"Planning","progress":0,"team":"","description":"","tasks":[],"files":[]}
    with st.form("project_edit_"+(p.get("id","new"))):
        st.subheader("Edit project" if old else "New project")
        st.text_input("Project ID",p.get("projectCode","Assigned automatically on save"),disabled=True,
                      key="project_code_"+p.get("id","new"))
        if not old:
            st.caption(f"New projects receive PRJ-{M.project_year():04d}-NNN. The sequence restarts at 001 each calendar year.")
        elif p.get("projectCodeBasis")=="legacy_assignment":
            st.caption("This existing project was assigned its ID when project numbering was introduced; its original creation date was not recorded.")
        a,b=st.columns(2)
        name=a.text_input("Project name",p["name"]);customer=b.text_input("Client name",p["client"])
        address=a.text_input("Project address",p["address"]);category=b.selectbox("Category",M.CATEGORIES,index=M.CATEGORIES.index(p["category"]))
        email=a.text_input("Email",p["email"]);phone=b.text_input("Client contact phone",p["phone"],placeholder="+1 613 555 0100")
        modes=["Keep current access","Confirm phone & enable client access","Disable client access"] if old else ["Confirm phone & enable client access","Disable client access"]
        portal_setting=st.selectbox("Client portal access",modes,index=0,
            help="Save to authorize the verified contact number for this project. Anyone who can verify that mobile number can see all active projects confirmed for it. Changing a number without confirming it disables access.")
        if old:
            current_portal=M.portal_phone(p)
            if current_portal:
                deadline=M.client_access_deadline(p)
                st.caption("Confirmed client phone: "+current_portal+(" · Enabled" if M.client_access_open(p) else " · Access ended"))
                if deadline:
                    st.caption("Client access expires "+deadline.astimezone(M.PROJECT_TIMEZONE).strftime("%b %d, %Y %I:%M %p %Z"))
            else:
                st.caption("Client portal is not confirmed for this contact. Select Confirm phone & enable client access to authorize it.")
        else:
            st.caption("Saving confirms the entered mobile number belongs to the intended client (leave blank if not available). The client signs in by SMS; no separate user registration.")
        st.caption("Clients retain access for 15 days after the project is marked Completed. Cancelled projects lose access immediately.")
        if not MANAGED:
            st.caption("Client SMS authentication operates only in configured secure mode.")
        start=a.date_input("Start date",date_value(p["start"]));end=b.date_input("Target completion",date_value(p["end"]))
        status=a.selectbox("Status",M.PROJECT_STATUSES,index=M.PROJECT_STATUSES.index(p["status"]));progress=b.number_input("Progress (%)",0,100,int(p["progress"]))
        team=st.text_input("Assigned team",p.get("team",""));desc=st.text_area("Scope / description",p.get("description",""))
        submitted=st.form_submit_button("Save project" if old else "Create project",type="primary")
    if submitted:
        def mutate(s):
            if not name.strip() or not customer.strip() or end<start:
                raise ValueError("Enter project and client names, and a valid date range.")
            value={**p,"id":p.get("id",M.uid()),"name":name.strip(),"client":customer.strip(),"address":address,"category":category,
                   "email":email,"phone":phone,"start":start.isoformat(),"end":end.isoformat(),"status":status,
                   "progress":100 if status=="Completed" else int(progress),"team":team,"description":desc}
            action={"Keep current access":"keep","Confirm phone & enable client access":"enable","Disable client access":"disable"}[portal_setting]
            if old:
                existing=M.project_by_id(s,value["id"])
                if not existing:
                    raise ValueError("The project is no longer available.")
                # The permanent reference and creation timestamp cannot be edited.
                for key in ("projectCode","createdAt","projectCodeBasis","projectCodeAssignedAt"):
                    if key in existing:value[key]=existing[key]
                    else:value.pop(key,None)
                M.stamp_project_completion(value,existing)
                previous_phone=M.portal_phone(existing)
                M.set_project_contact_portal(s,value,action,existing)
                if M.portal_phone(value)!=previous_phone and MANAGED:
                    M.access_audit(s,current_user,"Project client access changed","Confirmed mobile contact" if M.portal_phone(value) else "Client access disabled",value["id"])
                s["projects"]=[value if x["id"]==value["id"] else x for x in s["projects"]]
                M.event(s,f"Updated {value.get('projectCode','')} · {name}")
                return value["id"]
            M.set_project_contact_portal(s,value,action)
            pid=M.create_project(s,value)
            if M.portal_phone(value) and MANAGED:
                M.access_audit(s,current_user,"Project client access enabled","Confirmed mobile contact",pid)
            return pid
        ok,pid=write(mutate,"Project saved.")
        if ok:go("Projects",selected_project=pid,project_form=False)


def task_editor(p, old=None):
    t=old or {"name":"","start":M.today(),"end":M.today(1),"assignee":"","status":"Planned"}
    with st.form("task_"+p["id"]+"_"+t.get("id","new")):
        name=st.text_input("Task name",t["name"])
        a,b=st.columns(2)
        start=a.date_input("Start",date_value(t["start"]));end=b.date_input("Finish",date_value(t["end"]))
        who=a.text_input("Assigned to",t.get("assignee",""));status=b.selectbox("Task status",M.TASK_STATUSES,index=M.TASK_STATUSES.index(t["status"]))
        submitted=st.form_submit_button("Save task",type="primary")
    if submitted:
        def mutate(s):
            if not name.strip() or end<start:raise ValueError("Enter a task name and valid dates.")
            target=M.project_by_id(s,p["id"])
            value={**t,"id":t.get("id",M.uid()),"name":name,"start":start.isoformat(),"end":end.isoformat(),"assignee":who,"status":status}
            if old:target["tasks"]=[value if x["id"]==value["id"] else x for x in target["tasks"]]
            else:target["tasks"].append(value)
            M.event(s,"Scheduled "+name)
        success_rerun(write(mutate,"Task saved.")[0])


def file_review_controls(p,f,scope):
    if not admin or M.file_approval(f)!="Pending":
        return
    with st.form(f"review_{scope}_{f['id']}"):
        note=st.text_area("Review note (optional)",max_chars=1000,
                          help="Visible to the employee who submitted this file, not to the client.")
        a,b=st.columns(2)
        approve=a.form_submit_button("Approve & share",type="primary",width="stretch")
        reject=b.form_submit_button("Reject",width="stretch")
    if approve or reject:
        message="File approved and shared with the assigned active client." if approve else "File rejected. The client cannot access it."
        success_rerun(write(lambda s:M.review_project_file(s,p["id"],f["id"],approve,note,actor_id,demo=not SHARED),message)[0])


def render_project_file(p,f,scope):
    key=f"{scope}_{p['id']}_{f['id']}"
    file_bytes=base64.b64decode(f["content"])
    manual=M.file_section(f)=="documents"
    approval=M.file_approval(f)
    if f["mime"].startswith("image/"):
        try:
            st.image(file_bytes,width="stretch")
        except Exception:
            st.caption("Image preview unavailable. Download the file to view it.")
    else:
        st.caption(Path(f["name"]).suffix.removeprefix(".").upper()+" file")
    st.text(f["name"])
    st.caption(f"{f['category']} · {f['date']} · {len(file_bytes)/1024:.0f} KB")
    if not client:
        if approval=="Pending":
            st.warning("Pending admin approval")
        elif approval=="Rejected":
            st.error("Rejected — not shared")
        else:
            st.success("Approved · Shared with client" if f.get("shared") else
                       ("Approved · Private" if manual else "Approved · Team only"))
        if admin and f.get("uploadedByName"):
            st.caption("Submitted by: "+f["uploadedByName"])
        if f.get("reviewNote"):
            st.caption("Review feedback: "+f["reviewNote"])
        if admin and f.get("reviewedByName"):
            st.caption("Reviewed by: "+f["reviewedByName"])
    st.download_button("Download",file_bytes,file_name=f["name"],mime=f["mime"],
                       key="filedl_"+key,width="stretch")
    if not admin:
        return
    if approval=="Pending":
        file_review_controls(p,f,scope)
    if scope=="queue":
        return
    a,b=st.columns(2)
    if approval=="Approved":
        if a.button("Unshare" if f.get("shared") else "Share",key="fileshare_"+key):
            success_rerun(write(lambda s:M.set_project_file_sharing(s,p["id"],f["id"],not f.get("shared"),actor_id,demo=not SHARED),"File visibility updated.")[0])
    if b.button("Remove",key="fileremove_"+key):
        SS["confirm_remove_file"]=f["id"]
    if SS.get("confirm_remove_file")==f["id"]:
        st.warning("Remove this file from the project?")
        if st.button("Confirm removal",key="fileconfirm_"+key):
            def remove(s):
                project=M.project_by_id(s,p["id"])
                project["files"]=[x for x in project["files"] if x["id"]!=f["id"]]
                M.event(s,"Removed project file: "+f["name"])
            SS.pop("confirm_remove_file",None)
            success_rerun(write(remove,"File removed.")[0])


def project_files(p, section="media"):
    manual=section=="documents"
    files=[f for f in p["files"] if M.file_section(f)==section]
    if admin and SS.get("notification_file_id"):
        files.sort(key=lambda f:f["id"]!=SS.get("notification_file_id"))
    if manual:
        st.subheader("Uploaded project documents")
    if admin or employee:
        upload_label="Upload project documents" if manual else "Upload photo or design"
        categories=M.DOCUMENT_CATEGORIES if manual else ["Progress photo","Design drawing","Site plan","Other"]
        types=list(M.DOCUMENT_FILE_MIMES) if manual else ["jpg","jpeg","png","webp","pdf"]
        with st.expander(upload_label,expanded=not bool(files)):
            with st.form("file_"+section+"_"+p["id"],clear_on_submit=True):
                if employee:
                    st.caption("Your files will be submitted for administrator approval. Clients cannot see them until approved.")
                uploads=st.file_uploader("Choose files (max 3 MB each)" if manual else "Photos / PDFs (max 3 MB each)",
                    type=types,accept_multiple_files=True,max_upload_size=M.FILE_MAX//(1024*1024),
                    help="PDF, Word, Excel, PowerPoint, CSV, text and images." if manual else None)
                category=st.selectbox("Document category" if manual else "File category",categories)
                shared=st.checkbox("Share with client",help="Only assigned clients on active projects can access shared files.") if admin else False
                label=("Submit documents for approval" if manual else "Submit photos / designs for approval") if employee else ("Upload documents" if manual else "Upload file")
                submit=st.form_submit_button(label,type="primary")
            if submit:
                if uploads:
                    success_rerun(upload_files(p["id"],uploads,category,shared,section)[0])
                else:
                    st.error("Choose at least one file.")
    if not files:
        st.info("No uploaded project documents yet." if manual else "No project photos or designs yet.")
        return
    columns=st.columns(min(3,len(files)))
    for j,f in enumerate(files):
        with columns[j%len(columns)],st.container(border=True):
            render_project_file(p,f,"project_"+section)


def notification_time(raw):
    try:
        stamp=datetime.fromisoformat(raw)
        return stamp.astimezone(M.PROJECT_TIMEZONE).strftime("%b %d, %Y · %I:%M %p %Z")
    except (TypeError,ValueError):
        return str(raw)


def open_notification(n):
    if not admin:
        return
    ok,_=write(lambda state:M.mark_notifications_read(state,actor_id,[n["id"]],demo=not SHARED),"")
    if not ok:
        return
    p=M.project_by_id(raw_state,n["projectId"])
    if n["kind"]=="document":
        d=M.doc_by_id(raw_state,n["targetId"])
        if d:
            kind=d["type"]
            go({"Quote":"Quotes","Contract":"Contracts","Invoice":"Invoices"}[kind],
               selected_doc=d["id"],editing=None,**{"docsearch_"+kind:"","docstatus_"+kind:"All"})
            return
    if p:
        if n["kind"]=="file":
            f=next((f for f in p["files"] if f["id"]==n["targetId"]),None)
            if f and M.file_approval(f)=="Pending":
                go("File approvals",approval_project=p["id"],notification_file_id=f["id"])
                return
        tab="Documents" if n.get("section")=="documents" or n["kind"]=="document" else "Photos & designs"
        if n["kind"]=="project":
            tab="Documents"
        go("Projects",selected_project=p["id"],project_form=False,project_search="",
           project_tab=tab,notification_file_id=n["targetId"])
        return
    st.rerun()


def notifications_page():
    if not admin:
        return
    header("Notifications","Updates to employee submissions, project files and client documents.")
    notices=M.admin_notifications(raw_state,actor_id,demo=not SHARED)
    unread=[n for n in notices if actor_id not in n.get("readBy",[])]
    a,b,c=st.columns([1,1,1])
    a.metric("Unread",len(unread))
    b.metric("File approvals pending",len(M.pending_project_files(raw_state)))
    if c.button("Mark all as read",disabled=not unread,width="stretch"):
        success_rerun(write(lambda state:M.mark_notifications_read(state,actor_id,demo=not SHARED),"Notifications marked as read.")[0])
    filters=st.columns([1,1])
    visibility=filters[0].segmented_control("Notifications",["All","Unread"],default="All",key="notification_visibility")
    category=filters[1].selectbox("Type",["All changes","File uploads and changes","Quote, contract and invoice changes","Client access"],key="notification_category")
    shown=unread if visibility=="Unread" else notices
    mapping={"File uploads and changes":"file","Quote, contract and invoice changes":"document","Client access":"project"}
    if category in mapping:
        shown=[n for n in shown if n["kind"]==mapping[category]]
    if not shown:
        st.info("No notifications match this view." if notices else "New document and file changes will appear here.")
        return
    page_size=20
    page_count=(len(shown)+page_size-1)//page_size
    number=st.selectbox("Page",list(range(1,page_count+1)),key="notification_page_number") if page_count>1 else 1
    for n in shown[(number-1)*page_size:number*page_size]:
        is_unread=actor_id not in n.get("readBy",[])
        with st.container(border=True):
            left,right=st.columns([4,1])
            left.write(("🔵 " if is_unread else "")+n["action"])
            left.text(n["itemName"])
            left.caption(f"{n['projectCode']} · {n['projectName']}")
            left.write(n["detail"])
            left.caption(f"{n['actorName']} ({n['actorRole'].title()}) · {notification_time(n['at'])}")
            p=M.project_by_id(raw_state,n["projectId"])
            f=next((f for f in p["files"] if f["id"]==n["targetId"]),None) if p and n["kind"]=="file" else None
            label="Review file" if f and M.file_approval(f)=="Pending" else "Open record"
            if right.button(label,key="open_notice_"+n["id"],disabled=not p,width="stretch"):
                open_notification(n)
            if is_unread and right.button("Mark read",key="read_notice_"+n["id"],width="stretch"):
                success_rerun(write(lambda state:M.mark_notifications_read(state,actor_id,[n["id"]],demo=not SHARED),"Notification marked as read.")[0])
    st.caption(f"Showing up to {M.NOTIFICATION_LIMIT:,} most recent document changes.")


def file_approvals_page():
    if not admin:
        return
    header("File approvals","Review employee-submitted photos, designs and documents before sharing them with clients.")
    pending=M.pending_project_files(raw_state)
    st.metric("Awaiting approval",len(pending))
    if not pending:
        st.success("All employee submissions have been reviewed.")
        return
    project_ids=list(dict.fromkeys(p["id"] for p,f in pending))
    choices=["All projects"]+project_ids
    preferred=SS.pop("approval_project",None)
    selected=st.selectbox("Filter project",choices,index=choices.index(preferred) if preferred in choices else 0,
                          key=f"approval_filter_{SS.get('nav_epoch',0)}",format_func=lambda pid:pid if pid=="All projects" else project_label(M.project_by_id(raw_state,pid)))
    pending=[(p,f) for p,f in pending if selected=="All projects" or p["id"]==selected]
    pending.sort(key=lambda pair:(pair[1]["id"]==SS.get("notification_file_id"),pair[1].get("uploadedAt",pair[1].get("date",""))),reverse=True)
    cols=st.columns(min(2,len(pending)))
    for j,(p,f) in enumerate(pending):
        with cols[j%len(cols)],st.container(border=True):
            st.markdown("**"+project_label(p)+"**")
            if not M.active(p):
                st.info("Project access is closed to the client.")
            render_project_file(p,f,"queue")


def projects_page():
    header("Your projects" if client else "Projects","Project progress, scheduled work, drawings and site photos.")
    if client:st.info("Access is limited to projects confirmed for your mobile number and shared files. Completed projects remain accessible for 15 days." if MANAGED else "Client preview: eligible projects and shared files.")
    if admin:
        if st.button("＋ New project",type="primary"):
            SS["project_form"]=True
        if SS.get("project_form"):
            project_editor()
            if st.button("Cancel new project"):
                SS["project_form"]=False;st.rerun()
            return
    if not data["projects"]:
        st.info("No assigned active projects available." if not admin else "Create your first project.")
        return
    options=[p["id"] for p in data["projects"]]
    select=SS.get("selected_project")
    if select not in options:select=options[0]
    search=st.text_input("Search projects",placeholder="Project ID, project or client",key="project_search") if not client else ""
    matching=[p for p in data["projects"] if search.lower() in (p.get("projectCode","")+" "+p["name"]+" "+p["client"]+" "+p["category"]).lower()]
    if not matching:
        st.info("No matching projects.");return
    cards=st.columns(min(3,len(matching)))
    for j,p in enumerate(matching):
        with cards[j%len(cards)],st.container(border=True):
            st.markdown(f"**{p['name']}**")
            st.caption(f"{p.get('projectCode','')} · {p['client']} · {p['category']}")
            st.progress(p["progress"]/100,text=f"{p['status']} · {p['progress']}%")
            st.caption("Completion: "+pretty_date(p["end"]))
            if st.button("View project",key="card_"+p["id"],width="stretch"):
                go("Projects",selected_project=p["id"],project_form=False)
    options=[p["id"] for p in matching]
    select=select if select in options else options[0]
    pid=st.selectbox("Selected project",options,index=options.index(select),format_func=lambda x:project_label(M.project_by_id(data,x)),key="project_picker_"+str(SS.get("nav_epoch",0)))
    SS["selected_project"]=pid
    p=M.project_by_id(data,pid)
    st.divider();st.subheader(p["name"]);st.caption(p.get("projectCode","")+" · "+p["status"]+" · "+p["address"])
    deadline=M.client_access_deadline(p)
    if deadline and M.client_access_open(p) and (client or admin):
        st.info("Client portal access expires "+deadline.astimezone(M.PROJECT_TIMEZONE).strftime("%b %d, %Y at %I:%M %p %Z")+". Download any documents you need before this date." if client else "Client portal access expires "+deadline.astimezone(M.PROJECT_TIMEZONE).strftime("%b %d, %Y at %I:%M %p %Z")+".")
    tabs=st.tabs(["Overview","Schedule","Photos & designs","Documents"],
                 default=SS.pop("project_tab","Overview"),key=f"project_tabs_{pid}_{SS.get('nav_epoch',0)}")
    with tabs[0]:
        a,b=st.columns([1.5,1])
        a.write(p["description"] or "No description entered.")
        a.progress(p["progress"]/100,text=f"Project progress · {p['progress']}%")
        b.write("**Project ID:** "+p.get("projectCode","—"));b.write("**Client:** "+p["client"]);b.write("**Start:** "+pretty_date(p["start"]));b.write("**Completion:** "+pretty_date(p["end"]))
        if not client:b.write("**Team:** "+(p["team"] or "Unassigned"))
        if admin:
            with st.expander("Edit project details"):
                project_editor(p)
        elif employee and M.active(p):
            with st.form("employee_progress_"+pid):
                progress=st.slider("Update work progress (%)",0,100,int(p["progress"]))
                note=st.text_area("Progress note (admin only)",max_chars=1000)
                submit=st.form_submit_button("Save progress",type="primary")
            st.caption("Only an administrator can formally complete or close the project.")
            if submit:
                success_rerun(_commit(lambda s:M.employee_progress(s,pid,int(progress),note,actor_id,demo=not SHARED),"Progress updated.")[0])
    with tabs[1]:
        if p["tasks"]:table([{k:v for k,v in row.items() if k not in {"Project","Project ID"}} for row in all_tasks([p])])
        else:st.info("No scheduled work yet.")
        if admin:
            with st.expander("Add task"):
                task_editor(p)
            if p["tasks"]:
                with st.expander("Edit scheduled task"):
                    tid=st.selectbox("Task",[t["id"] for t in p["tasks"]],format_func=lambda x:next(t["name"] for t in p["tasks"] if t["id"]==x))
                    task_editor(p,next(t for t in p["tasks"] if t["id"]==tid))
        elif employee and M.active(p) and p["tasks"]:
            with st.form("employee_task_status_"+pid):
                tid=st.selectbox("Scheduled task",[t["id"] for t in p["tasks"]],format_func=lambda x:next(t["name"] for t in p["tasks"] if t["id"]==x))
                task=next(t for t in p["tasks"] if t["id"]==tid)
                status=st.selectbox("Task status",M.TASK_STATUSES,index=M.TASK_STATUSES.index(task["status"]))
                submit=st.form_submit_button("Update task status")
            if submit:
                success_rerun(_commit(lambda s:M.employee_task_status(s,pid,tid,status,actor_id,demo=not SHARED),"Scheduled task updated.")[0])
    with tabs[2]:
        project_files(p)
    with tabs[3]:
        project_files(p,section="documents")
        if admin or client:
            st.divider()
            st.subheader("Generated quotations, contracts and invoices")
            docs=[d for d in data["docs"] if d["projectId"]==p["id"]]
            if admin:
                quotes=M.project_quotes(raw_state,pid)
                if not quotes:
                    if st.button("＋ New quote for this project",key="pq_"+pid,type="primary"):
                        new_quote(pid)
                elif len(quotes)==1:
                    quote=quotes[0]
                    st.caption(f"Project quotation: {quote['number']} · R{len(quote['versions']):02d}")
                    a,b=st.columns(2)
                    if a.button("Open quote "+quote["number"],key="pq_open_"+pid,type="primary",width="stretch"):
                        open_doc(quote["id"])
                    if b.button("New quote revision",key="pq_revise_"+pid,width="stretch"):
                        go("Quotes",editing={"kind":"Quote","id":quote["id"]},editor_nonce=M.uid())
                else:
                    st.warning("This project has multiple older quote numbers. No new quote number can be created. Review the existing documents; their records and links have been preserved.")
            if docs:
                table(doc_rows(docs))
                doc_id=st.selectbox("Open document",[d["id"] for d in docs],format_func=lambda x:M.doc_by_id(data,x)["number"]+" · "+M.doc_by_id(data,x)["type"],key="project_doc_"+pid)
                if client:
                    document=M.doc_by_id(data,doc_id)
                    render_document(document,read_only=True,widget_prefix="client_"+pid)
                elif st.button("Open selected document",key="opendoc_"+pid):
                    open_doc(doc_id)
            else:st.info("No generated documents yet.")


def schedule_page():
    header("Schedule","Coordinate project tasks and upcoming work.")
    rows=all_tasks(data["projects"])
    if not rows:
        st.info("No scheduled work available.");return
    choices=["All projects"]+[p["projectCode"] for p in data["projects"]]
    labels={p["projectCode"]:project_label(p) for p in data["projects"]}
    choice=st.selectbox("Project",choices,format_func=lambda code:labels.get(code,code))
    if choice!="All projects":rows=[r for r in rows if r["Project ID"]==choice]
    c1,c2=st.columns(2)
    first=c1.date_input("Week beginning",date.today()-timedelta(days=date.today().weekday()))
    last=first+timedelta(days=6)
    c2.metric("Tasks this week",sum(r["Start"]<=last.isoformat() and r["Finish"]>=first.isoformat() for r in rows))
    daycols=st.columns(7)
    for j,c in enumerate(daycols):
        day=first+timedelta(days=j)
        with c,st.container(border=True):
            st.caption(day.strftime("%a %d %b"))
            for task in rows:
                if task["Start"]<=day.isoformat()<=task["Finish"]:
                    st.markdown("**"+task["Task"]+"**")
                    st.caption(task["Project ID"]+" · "+task["Project"])
    st.subheader("All scheduled work")
    table(rows)
    if admin:st.caption("Edit task dates and assignments from Projects → Schedule.")


# The document editor recreates the blue-table quotation structure and updates the totals/preview live.
def blue_label(label):
    st.markdown(f'<div class="sw-edit-header">{label}</div>',unsafe_allow_html=True)


def clause_editor(terms, tag):
    """Editable, numbered conditions. Widget keys keep edits intact when adding rows."""
    key=tag+"_clause_rows"
    if key not in SS:
        SS[key]=[{"id":M.uid(),**copy.deepcopy(t)} for t in terms]
    result=[]
    for ix,row in enumerate(SS[key],1):
        rid=row["id"]
        with st.container(border=True):
            title=st.text_input(f"Clause {ix} heading",row["title"],key=tag+"_ct_"+rid,max_chars=140)
            body=st.text_area(f"Clause {ix} text",row["body"],height=88,key=tag+"_cb_"+rid,max_chars=4500)
            if st.button("Remove clause",key=tag+"_remove_"+rid,disabled=len(SS[key])==1):
                SS[key]=[r for r in SS[key] if r["id"]!=rid];st.rerun()
            result.append({"title":title.strip(),"body":body.strip()})
    if st.button("＋ Add condition",key=tag+"_clause_add",disabled=len(SS[key])>=30):
        SS[key].append({"id":M.uid(),"title":"","body":""});st.rerun()
    return result


def contract_fields(details,tag,version,editable_completion=False):
    st.subheader("Contract terms and signatures")
    st.caption("Edit the sample clauses for this project. Specify the actual warranty, payment schedule, permit responsibilities and any mandatory cancellation disclosures before signing.")
    a,b=st.columns(2)
    start=a.date_input("Planned start date",date_value(details.get("startDate")),key=tag+"_start")
    if editable_completion:
        version["completion"]=b.date_input("Target completion date",date_value(version.get("completion")),key=tag+"_end").isoformat()
    else:
        b.text_input("Target completion",pretty_date(version.get("completion")),disabled=True,key=tag+"_end_display")
    a,b=st.columns(2)
    client_name=a.text_input("Client signatory name",details.get("clientSignatory") or version.get("client",""),key=tag+"_client_sign",max_chars=160)
    rep=b.text_input("Company representative name",details.get("companySignatory",""),key=tag+"_company_sign",max_chars=160,placeholder="Name of authorized signatory")
    rep_title=b.text_input("Company representative title",details.get("companyTitle","Authorized representative"),key=tag+"_company_title",max_chars=160)
    a.caption("Both parties sign and date the printed or downloaded agreement; this version does not capture electronic signatures.")
    st.markdown("**Payment particulars**")
    kinds=["Unspecified (legacy)"]+M.CONTRACT_PROJECT_TYPES if not details.get("projectType") else M.CONTRACT_PROJECT_TYPES
    current_type=details.get("projectType") or "Unspecified (legacy)"
    if current_type not in kinds:current_type=kinds[0]
    a,b=st.columns(2)
    project_type=a.selectbox("Client / project type",kinds,index=kinds.index(current_type),key=tag+"_project_type")
    invoice_days=None
    if project_type in M.CONTRACT_PROJECT_TYPES:
        suggested=details.get("invoiceDays") if project_type==details.get("projectType") else None
        if type(suggested) is not int or not 1<=suggested<=90:suggested=M.CONTRACT_PAYMENT_DAYS[project_type]
        invoice_days=int(b.number_input("Invoice payment period (calendar days)",1,90,suggested,key=tag+"_invoice_days_"+project_type))
        if invoice_days>28:
            st.warning("Use a term over 28 days only where Ontario Construction Act prompt-payment requirements do not apply and the parties agree.")
        if project_type=="Residential":
            st.caption("Residential default: Net 7, subject to applicable statutory payment, notice and holdback rights. Ontario recommends modest deposits (typically no more than 10% for home renovations).")
            if float(M.deposit_amount(version))>float(M.calc(version)["total"])*.1+.005:
                st.warning("The required residential deposit exceeds 10% of the price. Review the amount against the accepted quotation and the Ontario consumer guidance before signing.")
        else:
            st.caption("Commercial default: Net 28. Net 30 only if legally permitted; check whether the Construction Act applies.")
    else:
        b.caption("Existing agreement: no new structured payment period unless a type is selected.")
    payment_schedule=st.text_area("Payment schedule / milestones",details.get("paymentSchedule",""),height=100,key=tag+"_payment_schedule",max_chars=4500,
        placeholder="State deposit, specific milestone amounts or percentages, and timing of progress/final invoices.")
    with st.expander("Terms and conditions — editable clauses",expanded=False):
        if st.button("Load current company terms",key=tag+"_load_company_terms"):
            SS[tag+"_clause_rows"]=[{"id":M.uid(),**copy.deepcopy(t)} for t in M.contract_template(raw_state)]
            st.rerun()
        terms=clause_editor(details.get("terms") or M.DEFAULT_CONTRACT_TERMS,tag)
    special=st.text_area("Special conditions / project-specific details",details.get("specialConditions",""),height=125,key=tag+"_special",max_chars=4500,
        placeholder="Enter specific warranty, materials/exclusions, permit duties, subcontractors, contracting place and names of soliciting/negotiating staff, and the applicable prescribed notices.")
    if project_type=="Residential":
        st.info("Before signing, complete the required business address, agreement date and place, specific warranty, subcontractors, payment milestones, and any required statutory cancellation notice. The terms template is not the prescribed notice. Provide a retainable signed copy to the client.")
        st.markdown("[Ontario home renovation contract requirements](https://www.ontario.ca/page/guide-home-renovation-and-roofing-businesses) · [General Regulation, O. Reg. 17/05](https://www.ontario.ca/laws/regulation/050017)")
    result={"startDate":start.isoformat(),"clientSignatory":client_name.strip(),"companySignatory":rep.strip(),"companyTitle":rep_title.strip(),"terms":terms,"specialConditions":special.strip()}
    if project_type in M.CONTRACT_PROJECT_TYPES:
        result.update(projectType=project_type,invoiceDays=invoice_days,paymentSchedule=payment_schedule.strip())
    elif payment_schedule.strip():
        result["paymentSchedule"]=payment_schedule.strip()
    return result


def contract_builder(editing):
    header("Create contract agreement","Convert an accepted quotation into a linked agreement without altering its price, scope or revision history.")
    if st.button("Back to contracts"):
        go("Contracts",editing=None)
    allowed=M.eligible_quotes(raw_state)
    if not allowed:
        st.info("No accepted quotations are available. In Quotes, record the client's acceptance first; each accepted quote can generate one contract.")
        if st.button("Go to quotes"):go("Quotes",editing=None)
        return
    ids=[d["id"] for d in allowed]
    picked=editing.get("source")
    if picked and picked not in ids:
        st.warning("The selected quote is no longer eligible. It may already have a contract or its current revision may not be accepted.")
        if st.button("Choose another accepted quote"):go("Contracts",editing={"kind":"Contract","source":None},editor_nonce=M.uid())
        return
    nonce=SS.get("editor_nonce","contract")
    chosen=st.selectbox("Accepted quotation",ids,index=ids.index(picked) if picked in ids else 0,
        format_func=lambda i:M.doc_by_id(raw_state,i).get("projectCode","")+" · "+M.doc_by_id(raw_state,i)["number"]+" · "+M.latest(M.doc_by_id(raw_state,i))["client"]+" · R"+str(len(M.doc_by_id(raw_state,i)["versions"])).zfill(2),
        key="contract_source_"+nonce)
    quote=M.doc_by_id(raw_state,chosen)
    rev=len(quote["versions"])
    if picked==chosen and editing.get("sourceRevision") not in (None,rev):
        st.warning("The quotation has a different accepted revision. Return to Quotes and review that revision first.")
        return
    v=copy.deepcopy(M.latest(quote))
    v.update(date=M.today(),due="",reason=f"Converted from {quote['number']} R{rev:02d}",company=copy.deepcopy(raw_state["company"]))
    default=M.default_contract_details(raw_state,v,quote["projectId"])
    tag=f"contract_{nonce}_{chosen}_{rev}"
    virtual={"type":"Contract","number":"Assigned on save","projectCode":quote["projectCode"],"sourceNumber":quote["number"],"sourceRevision":rev,
             "quoteNumber":quote["number"],"versions":[v],"payments":[],"status":"Draft","currentRevision":1}
    with st.container(border=True):
        st.markdown("**"+v["title"]+"**")
        st.caption(quote["projectCode"]+" · "+v["client"]+" · "+v["address"])
        a,b,c=st.columns(3)
        a.metric("Quote",quote["number"]);b.metric("Source revision",f"R{rev:02d}");c.metric("Contract total",M.money(M.calc(v)["total"]))
        st.caption("A new contract number is assigned when saved. The accepted commercial schedule is copied exactly.")
    details=contract_fields(default,tag,v,editable_completion=True)
    v["contractDetails"]=details
    with st.expander("Contract agreement preview",expanded=True):
        st.markdown(html_preview(virtual,v,1),unsafe_allow_html=True)
    if not v["company"].get("address","").strip():
        st.warning("Complete your legal business name and physical business address in Company settings before signing. They are included in the agreement snapshot.")
    st.warning("The revised terms are a draft business template, not a lawyer-approved contract. Complete project-specific requirements and prescribed notices before issuing or signing.")
    if st.button("Create contract agreement",type="primary",key=tag+"_create"):
        ok,new_id=write(lambda state:M.convert(state,chosen,details,expected_revision=rev,target_completion=v["completion"]),"Contract agreement created.")
        if ok:go("Contracts",editing=None,selected_doc=new_id)


def work_scope_editor(base,tag,new=False):
    blue_label("DESCRIPTION OF WORK")
    st.caption("Add main tasks and their priced subtasks. Task subtotals and line totals are calculated automatically.")
    key=tag+"_work_tasks_v10"
    if key not in SS:
        SS[key]=M.editor_work(base,new=new)
    model=SS[key]
    tasks=[];items=[]
    for idx,task in enumerate(model,1):
        tid=task["id"];prefix=tag+"_task_"+tid
        with st.container(border=True):
            title_col,delete_col=st.columns([5,1],vertical_alignment="center")
            title=title_col.text_input(f"Main task {idx:02d}",task["title"],key=prefix+"_title",max_chars=200,placeholder="e.g. Bedroom Flooring Renovation")
            if delete_col.button("Remove task",key=prefix+"_delete",disabled=len(model)==1,width="stretch"):
                SS[key]=[t for t in model if t["id"]!=tid];st.rerun()
            show=st.checkbox("Show subtask prices on client documents",value=task.get("showPrices",True),key=prefix+"_prices",
                             help="When unchecked, the printable document shows quantities, descriptions and the main task subtotal, but not individual subtask prices.")
            tasks.append({"id":tid,"title":title.strip(),"showPrices":show})
            label_columns=st.columns([.75,4,1.1,1.3,1.3,1.5,.65])
            for col,label in zip(label_columns,["Item","Description","Qty","Unit","Unit price","Line total",""]):
                with col:blue_label(label or " ")
            group_items=[]
            for j,row in enumerate(task["items"],1):
                rid=row["id"];rkey=prefix+"_row_"+rid
                a,b,c,d,e,f,g=st.columns([.75,4,1.1,1.3,1.3,1.5,.65],vertical_alignment="center")
                a.write(f"{idx}.{j}")
                desc=b.text_area(f"Subtask {idx}.{j}",row["desc"],height=80,key=rkey+"_desc",label_visibility="collapsed",placeholder="Description of work")
                qty=c.number_input(f"Quantity {idx}.{j}",min_value=0.001,value=max(.001,float(row["qty"])),step=1.0,format="%.3f",key=rkey+"_qty",label_visibility="collapsed")
                unit=d.selectbox(f"Unit {idx}.{j}",M.WORK_UNITS,index=M.WORK_UNITS.index(row.get("unit","Lump sum")),key=rkey+"_unit",label_visibility="collapsed")
                price=e.number_input(f"Unit price {idx}.{j}",min_value=0.0,value=float(row["price"]),step=50.0,format="%.2f",key=rkey+"_price",label_visibility="collapsed")
                item={"taskId":tid,"desc":desc,"qty":float(qty),"unit":unit,"price":float(price)}
                f.markdown("**"+M.money(M.line_amount(item))+"**")
                if g.button("×",key=rkey+"_remove",help="Remove subtask",disabled=len(task["items"])==1):
                    task["items"]=[r for r in task["items"] if r["id"]!=rid];st.rerun()
                group_items.append(item)
            a,b=st.columns([2,1])
            if a.button("＋ Add subtask",key=prefix+"_add"):
                task["items"].append({"id":M.uid(),"desc":"","qty":1.0,"unit":"Lump sum","price":0.0});st.rerun()
            b.metric(f"Task {idx:02d} subtotal",M.money(M.task_amount(group_items)))
            items.extend(group_items)
    if st.button("＋ Add main task",key=tag+"_add_task",type="secondary"):
        model.append({"id":M.uid(),"title":"","showPrices":True,"items":[{"id":M.uid(),"desc":"","qty":1.0,"unit":"Lump sum","price":0.0}]});st.rerun()
    if "workTasks" not in base and not new:
        st.caption("This revision starts with the original line items under Scope of work. Earlier revisions keep their original flat layout.")
    return tasks,items


def deposit_editor(base,tag,kind,project_total):
    """Edit deposit terms independently of actual payment records."""
    state_key=tag+"_deposit_values"
    if state_key not in SS:
        SS[state_key]={"fixed":float(M.deposit_amount(base)),"percentage":float(base.get("depositPercent",0))}
    values=SS[state_key]
    options=["fixed","percentage"]
    label="Deposit terms" if kind=="Invoice" else "Required deposit"
    mode=st.radio("Deposit method",options,index=options.index(base.get("depositMode","fixed")),
                  format_func=lambda x:{"fixed":"Fixed amount (CAD)","percentage":"Percentage of total (%)"}[x],
                  horizontal=True,key=tag+"_deposit_mode")
    st.caption(f"Project total including HST, after discount: {M.money(project_total)}.")
    if mode=="percentage":
        percent=st.number_input(label+" (%)",min_value=0.0,max_value=100.0,
                                value=values["percentage"],step=5.0,format="%.2f",key=tag+"_deposit_percent")
        values["percentage"]=float(percent)
        terms={"depositMode":mode,"depositPercent":float(percent)}
        terms["deposit"]=float(M.deposit_amount(terms,project_total))
        st.metric(label,M.money(terms["deposit"]))
    else:
        amount=st.number_input(label+" (CAD)",min_value=0.0,value=values["fixed"],
                               step=100.0,format="%.2f",key=tag+"_deposit_fixed")
        values["fixed"]=float(amount)
        terms={"depositMode":mode,"deposit":float(amount)}
        if M.decimal(amount)>M.decimal(project_total):
            st.warning("Required deposit exceeds the project total. Reduce the amount before saving.")
    st.caption("The deposit is part of the project total and is not recorded as a payment until payment is received.")
    return terms


def doc_editor(editing):
    doc=M.doc_by_id(raw_state,editing.get("id")) if editing.get("id") else None
    kind=doc["type"] if doc else "Quote"
    if not raw_state["projects"]:
        st.warning("Create a project before creating a quotation.")
        if st.button("Create project"):go("Projects",project_form=True)
        return
    header("New revision" if doc else "New quotation","Fill in the reference-style document. Totals and the printable preview update as you edit.")
    if st.button("Back to documents"):
        go(page,editing=None)
    if editing.get("id") and not doc:
        st.warning("The document is no longer available. Return to the document list.")
        return
    nonce=SS.get("editor_nonce","editor")
    if doc:
        pid=doc["projectId"]
        if not M.project_by_id(raw_state,pid):
            st.error("The linked project is unavailable.")
            return
    else:
        # The dropdown excludes projects that already have a quote, including
        # quotes saved by another administrator since this editor was opened.
        eligible=M.projects_without_quotes(raw_state)
        if not eligible:
            st.info("All existing projects already have a quote number. Open a quotation and select New revision, or create a new project.")
            if st.button("View existing quotes"):go("Quotes",editing=None)
            if st.button("Create another project"):go("Projects",project_form=True)
            return
        pids=[p["id"] for p in eligible]
        requested=editing.get("project")
        if requested and requested not in pids:
            existing=M.project_quotes(raw_state,requested)
            if existing:
                st.warning("This project already has a quotation. Use its existing quote number.")
                if st.button("Open existing quotes"):
                    go("Quotes",editing=None,selected_doc=existing[0]["id"])
                return
        pid=st.selectbox("Linked project",pids,index=pids.index(requested) if requested in pids else 0,
            format_func=lambda x:project_label(M.project_by_id(raw_state,x)),key="ed_project_"+nonce)
        st.caption("Only projects without a quote appear here. All subsequent changes use revisions of that project's existing quote.")
    project=M.project_by_id(raw_state,pid)
    base=copy.deepcopy(M.latest(doc)) if doc else M.version_for(project,raw_state["company"])
    tag=f"ed_{nonce}_{pid}_{doc['id'] if doc else 'new'}"
    rev=len(doc["versions"])+1 if doc else 1
    virtual=copy.deepcopy(doc) if doc else {"type":"Quote","number":"Assigned on save","projectCode":project["projectCode"],"versions":[base],"payments":[],"status":"Draft"}
    virtual["currentRevision"]=rev
    with st.container(border=True):
        a,b=st.columns([1.15,1])
        a.markdown("**"+raw_state["company"]["name"]+"**")
        b.markdown("### "+TITLE[kind])
        blue_label("Document Details")
        st.text_input("Project ID",project["projectCode"],disabled=True,key=tag+"_project_code")
        a,b,c=st.columns(3)
        a.text_input("Document No.",virtual["number"],disabled=True,key=tag+"_number")
        b.text_input("Revision",f"R{rev:02d}",disabled=True,key=tag+"_rev")
        if kind=="Quote":
            approximate_start=c.date_input("Approx. start date",date_value(base.get("approximateStart") or project.get("start")),key=tag+"_approximate_start")
            completion=date_value(project.get("end") or base.get("completion"))
        else:
            completion=c.date_input("Completion",date_value(base["completion"]),key=tag+"_completion")
        blue_label("RECIPIENT")
        a,b=st.columns(2)
        customer=a.text_input("Client name",base["client"],key=tag+"_client")
        address=b.text_input("Address",base["address"],key=tag+"_address")
        phone=a.text_input("Phone",base["phone"],key=tag+"_phone")
        email=b.text_input("Email",base["email"],key=tag+"_email")
        title=a.text_input("Project title",base["title"],key=tag+"_title")
        issued=b.date_input("Document date",date_value(base["date"]),key=tag+"_date")
        due=st.date_input("Payment due",date_value(base.get("due")),key=tag+"_due").isoformat() if kind=="Invoice" else ""
        work_tasks,items=work_scope_editor(base,tag,new=doc is None)
        left,right=st.columns([1.15,1])
        with left:
            blue_label("Note to Client")
            notes=st.text_area("Notes",base.get("notes",""),height=128,key=tag+"_notes",label_visibility="collapsed")
        with right:
            blue_label("Totals")
            discount=st.number_input("Discount (CAD)",min_value=0.0,value=float(base.get("discount",0)),step=25.0,key=tag+"_discount")
            tax=st.number_input("HST (%)",min_value=0.0,max_value=100.0,value=float(base.get("tax",13)),step=0.5,key=tag+"_tax")
            if items:
                totals=M.calc({"items":items,"discount":discount,"tax":tax})
                a,b=st.columns(2);a.metric("Subtotal",M.money(totals["subtotal"]));b.metric("HST",M.money(totals["hst"]))
                st.metric("Total CAD",M.money(totals["total"]))
        a,b=st.columns(2)
        with a:
            blue_label("Company Details")
            c=raw_state["company"]
            st.write(c["name"])
            st.caption(f"HST: {c['hst'] or 'Not entered'} · {c['phone']}" if kind=="Invoice" else c["phone"])
            st.caption(c["email"])
        with b:
            blue_label("Payment Details")
            payment=st.text_input("Payment type",base.get("payment",c["payment"]),key=tag+"_payment")
            deposit_terms=deposit_editor(base,tag,kind,M.calc({"items":items,"discount":discount,"tax":tax})["total"])
        reason=st.text_input("Revision reason",key=tag+"_reason",placeholder="Reason for changing scope or price") if doc else "Initial issue"
    v={"title":title,"client":customer,"address":address,"phone":phone,"email":email,"date":issued.isoformat(),"completion":completion.isoformat(),
       "due":due,"workTasks":work_tasks,"items":items,"discount":float(discount),"tax":float(tax),**deposit_terms,"notes":notes,"payment":payment,
       "company":copy.deepcopy(raw_state["company"]),"reason":reason,"createdAt":M.timestamp()}
    if kind=="Quote":
        v["approximateStart"]=approximate_start.isoformat()
    elif base.get("approximateStart"):
        v["approximateStart"]=base["approximateStart"]
    if kind=="Contract":
        details=base.get("contractDetails") or M.default_contract_details(raw_state,v,doc["projectId"])
        v["contractDetails"]=contract_fields(details,tag+"_contract",v)
    # The live preview is a separate, printable document made from the current widget values.
    with st.expander("Live quotation / document preview",expanded=True):
        preview_doc=copy.deepcopy(virtual);preview_doc["versions"]=[v]
        st.markdown(html_preview(preview_doc,v,rev),unsafe_allow_html=True)
    a,b=st.columns([1,2])
    if a.button("Save new revision" if doc else "Create quote",type="primary",key=tag+"_save"):
        if doc:
            ok,_=write(lambda s:M.revise(s,doc["id"],v,reason),"Revision saved.")
            if ok:go(page,editing=None,selected_doc=doc["id"])
        else:
            ok,new_id=write(lambda s:M.create_quote(s,pid,v),"Quotation created.")
            if ok:go("Quotes",editing=None,selected_doc=new_id)
    b.caption("Saving a revision preserves every prior version. Converted documents remain linked to their source revision.")


def render_document(doc, read_only=False, widget_prefix=""):
    scope=widget_prefix or doc["id"]
    revisions=list(range(1,len(doc["versions"])+1))
    if read_only:
        rev=len(doc["versions"]);visible_rev=doc.get("currentRevision",rev)
    else:
        rev=st.selectbox("Document revision",revisions,index=len(revisions)-1,
                         format_func=lambda n:f"R{n:02d} · {doc['versions'][n-1].get('reason','Revision')}",
                         key=f"revision_{scope}_{len(revisions)}")
        visible_rev=rev
    v=doc["versions"][rev-1]
    current=rev==len(doc["versions"])
    if not current:st.warning("Archived revision — the current document status and payments refer to the latest revision.")
    left,right=st.columns([1.95,1],vertical_alignment="top")
    with left:
        st.markdown(html_preview(doc,v,visible_rev),unsafe_allow_html=True)
        try:
            pdf=pdf_bytes(doc,v,visible_rev)
            st.download_button("Download formatted PDF",pdf,file_name=f"{doc.get('projectCode','Project')}_{doc['number']}_R{visible_rev:02d}.pdf",mime="application/pdf",key=f"pdf_{scope}_{visible_rev}",width="stretch")
        except Exception:
            st.error("PDF rendering failed. Check the document content and retry.")
    with right:
        with st.container(border=True):
            st.subheader("Document workflow")
            st.write(f"**{doc['number']}** · {M.doc_status(doc)}")
            st.caption("Project ID: "+doc.get("projectCode","—"))
            st.metric("Document total",M.money(M.calc(v)["total"]))
            if doc.get("sourceNumber"):st.caption(f"Source: {doc['sourceNumber']} · R{doc['sourceRevision']:02d}")
            if admin and not read_only and current:
                if st.button("New revision",key="edit_"+scope,width="stretch"):
                    go(page,editing={"id":doc["id"],"kind":doc["type"]},editor_nonce=M.uid())
                next_status=M.TRANSITIONS[doc["type"]].get(doc["status"])
                if next_status:
                    confirm=st.checkbox("I confirm both parties have signed this contract revision externally." if next_status=="Signed" else f"I confirm the document has been {next_status.lower()} externally.",key="confirm_"+scope+next_status)
                    if st.button("Record "+next_status.lower()+" status",type="primary",disabled=not confirm,key="status_"+scope):
                        success_rerun(write(lambda s:M.transition(s,doc["id"],next_status),"Status updated.")[0])
                    st.caption("This records status only; it does not send email or sign an agreement.")
                linked=next((d for d in data["docs"] if d.get("sourceId")==doc["id"]),None)
                if linked:
                    if st.button("Open "+linked["type"].lower(),key="linked_"+scope,width="stretch"):
                        open_doc(linked["id"])
                elif (doc["type"],doc["status"]) in {("Quote","Accepted"),("Contract","Signed")}:
                    next_type="contract" if doc["type"]=="Quote" else "invoice"
                    if st.button("Create "+next_type,type="primary",key="convert_"+scope,width="stretch"):
                        if next_type=="contract":
                            go("Contracts",editing={"kind":"Contract","source":doc["id"],"sourceRevision":len(doc["versions"])},editor_nonce=M.uid())
                        else:
                            ok,new_id=write(lambda s:M.convert(s,doc["id"]),f"{next_type.title()} created.")
                            if ok:go("Invoices",selected_doc=new_id,editing=None)
        if doc["type"]=="Invoice":
            with st.container(border=True):
                st.subheader("Payments")
                c1,c2=st.columns(2)
                c1.metric("Received",M.money(M.paid(doc)));c2.metric("Balance",M.money(M.balance(doc)))
                if doc["payments"]:
                    table([{"Project ID":doc.get("projectCode","—"),"Date":p["date"],"Method":p["method"],"Amount":M.money(p["amount"])} for p in doc["payments"]])
                if admin and not read_only and current and doc["status"]=="Issued" and M.balance(doc)>0:
                    with st.form("payment_"+scope,clear_on_submit=True):
                        amount=st.number_input("Payment amount (CAD)",min_value=.01,max_value=float(M.balance(doc)),value=float(M.balance(doc)),step=.01)
                        paid_on=st.date_input("Date received",date.today())
                        method=st.selectbox("Payment method",M.PAYMENT_METHODS)
                        ref=st.text_input("Reference / note")
                        submit=st.form_submit_button("Record payment",type="primary")
                    if submit:success_rerun(write(lambda s:M.record_payment(s,doc["id"],amount,paid_on.isoformat(),method,ref),"Payment recorded.")[0])
        if admin and not read_only:
            with st.container(border=True):
                st.subheader("Revision history")
                for ix,x in reversed(list(enumerate(doc["versions"],1))):
                    st.markdown(f"**R{ix:02d}** · {x.get('reason','Revision')}")
                    states=[y["status"] for y in doc.get("statusHistory",[]) if y["revision"]==ix]
                    st.caption(f"{x.get('createdAt','')[:10]} · {M.money(M.calc(x)['total'])}"+(" · "+states[-1] if states else ""))


def docs_page(kind):
    editing=SS.get("editing")
    if editing and editing.get("kind")==kind:
        if kind=="Contract" and not editing.get("id"):
            contract_builder(editing)
        else:
            doc_editor(editing)
        return
    label={"Quote":"Quotes","Contract":"Contracts","Invoice":"Invoices"}[kind]
    header(label,{"Quote":"One quote number per project. Track changes through quotation revisions.","Contract":"Agreements converted from accepted quotes.","Invoice":"Issued invoices, payments and outstanding balances."}[kind])
    docs=[d for d in data["docs"] if d["type"]==kind]
    cols=st.columns(4)
    cols[0].metric("Documents",len(docs));cols[1].metric("Total value",M.money(sum(M.calc(M.latest(d))["total"] for d in docs)))
    if kind=="Invoice":
        cols[2].metric("Payments",M.money(sum(M.paid(d) for d in docs)))
        cols[3].metric("Outstanding",M.money(sum(M.balance(d) for d in docs if d["status"]=="Issued")))
    else:
        cols[2].metric("Drafts",sum(d["status"]=="Draft" for d in docs));cols[3].metric("Accepted" if kind=="Quote" else "Signed",sum(d["status"]==("Accepted" if kind=="Quote" else "Signed") for d in docs))
    if kind=="Quote":
        available=M.projects_without_quotes(raw_state)
        if st.button("＋ New quote",type="primary",disabled=not available):
            new_quote()
        if not available:
            st.caption("All projects already have quotations." if raw_state["projects"] else "Create a project first.")
            st.caption("For changes to an existing quote, open it and select New revision.")
        duplicates=M.duplicate_quote_projects(raw_state)
        if duplicates:
            names=", ".join(p["name"] for p in duplicates)
            st.warning(f"Older duplicate quote numbers exist for: {names}. Existing documents and contract links are preserved; no further quote numbers can be created for these projects. Review those records before issuing further documents.")
    elif kind=="Contract":
        a,b=st.columns(2)
        if a.button("＋ New contract from accepted quote",type="primary"):
            go("Contracts",editing={"kind":"Contract","source":None},editor_nonce=M.uid())
        if b.button("View quotes"):go("Quotes",editing=None)
    else:
        if st.button("View contracts"):go("Contracts",editing=None)
    if not docs:
        st.info("No documents yet.");return
    a,b=st.columns(2)
    search=a.text_input("Search documents",key="docsearch_"+kind,placeholder="Document number, project ID or client")
    statuses=["All"]+sorted({M.doc_status(d) for d in docs})
    status=b.selectbox("Status",statuses,key="docstatus_"+kind)
    shown=[d for d in docs if search.lower() in (d["number"]+" "+d.get("projectCode","")+" "+M.latest(d)["client"]+" "+M.latest(d)["title"]).lower() and (status=="All" or M.doc_status(d)==status)]
    if not shown:
        st.info("No matching documents.");return
    table(doc_rows(shown))
    ids=[d["id"] for d in shown];sel=SS.get("selected_doc")
    if sel not in ids:sel=ids[0]
    doc_id=st.selectbox("Open document",ids,index=ids.index(sel),format_func=lambda x:M.doc_by_id(data,x)["number"]+" · "+M.doc_by_id(data,x).get("projectCode","")+" · "+M.latest(M.doc_by_id(data,x))["client"],key=f"doc_picker_{kind}_{SS.get('nav_epoch',0)}")
    SS["selected_doc"]=doc_id
    document=M.doc_by_id(data,doc_id)
    st.divider();st.subheader(document["number"]+" · "+document["type"]);st.caption(document.get("projectCode",""))
    render_document(document)


def payments_page():
    header("Payments","Monitor invoice balances and all recorded payments.")
    invoices=[d for d in data["docs"] if d["type"]=="Invoice"]
    issued=[d for d in invoices if d["status"]=="Issued"]
    metrics=st.columns(4)
    metrics[0].metric("Invoiced",M.money(sum(M.calc(M.latest(d))["total"] for d in issued)))
    metrics[1].metric("Received",M.money(sum(M.paid(d) for d in invoices)))
    metrics[2].metric("Outstanding",M.money(sum(M.balance(d) for d in issued)))
    metrics[3].metric("Overdue",M.money(sum(M.balance(d) for d in issued if M.doc_status(d)=="Overdue")))
    ledger=[]
    for d in invoices:
        for p in d["payments"]:
            ledger.append({"Project ID":d.get("projectCode","—"),"Date":p["date"],"Invoice":d["number"],"Client":M.latest(d)["client"],"Method":p["method"],"Reference":p["reference"],"Amount":M.money(p["amount"])})
    st.subheader("Payment ledger")
    if ledger:table(sorted(ledger,key=lambda x:x["Date"],reverse=True))
    else:st.info("No payments recorded yet.")
    if st.button("Open invoices"):go("Invoices",editing=None)


def users_access_page():
    if not admin:
        return
    header("Users & Access","Manage staff accounts, client contact access and access history.")
    if not MANAGED:
        st.info("Secure account management is available once STONEWAY_MODE is set to secure and Supabase is configured.")
        if SHARED and st.button("Open legacy accounts"):
            go("Company settings")
        if not SHARED:
            table([{"Name":"Company owner","Role":"Administrator","Sign-in":"Email + password + MFA","Projects":"All"},
                   {"Name":"Employee preview","Role":"Employee","Sign-in":"Phone OTP","Projects":"Assigned"},
                   {"Name":"Client preview","Role":"Client","Sign-in":"Phone OTP","Projects":"Assigned"}])
            st.caption("Illustrative accounts only; demo roles do not grant real access.")
        return
    users=raw_state["users"]
    owner=bool(current_user.get("isOwner"))
    a,b,c=st.columns(3)
    a.metric("Administrators",sum(u["role"]=="admin" and bool(u.get("authId")) and u.get("active") for u in users))
    b.metric("Employees",sum(u["role"]=="employee" and bool(u.get("authId")) and u.get("active") for u in users))
    c.metric("Clients activated",sum(u["role"]=="client" and bool(u.get("authId")) and u.get("active") and bool(M.contact_client_projects(raw_state,u.get("phone"))) for u in users))
    table([{"Name":u["name"],"Role":"Owner" if u.get("isOwner") else u["role"].title(),
            "Registered login":u.get("email") or u.get("phone") or "—",
            "State":("Active" if u.get("active") else "Disabled") if u.get("authId") else "Legacy — not linked",
            "Projects":"All" if u["role"]=="admin" else ", ".join(project_label(M.project_by_id(raw_state,pid)) for pid in M.effective_user(raw_state,u).get("projectIds",[]) if M.project_by_id(raw_state,pid))}
           for u in users])
    st.subheader("Project client access")
    st.caption("No separate client registration: confirm the contact phone in the project. Clients activate their account at their first SMS verification.")
    contact_rows=[]
    for p in raw_state["projects"]:
        number=M.portal_phone(p)
        account=M.phone_account(raw_state,number)
        deadline=M.client_access_deadline(p)
        if not M.client_access_open(p):
            status="Closed — access ended"
        elif not number:
            status="Needs phone confirmation" if p.get("phone") else "No contact phone"
        elif account and (not account.get("active") or not account.get("authId") or account["role"]!="client"):
            status="Account blocked"
        elif account and account.get("authId"):
            status="Activated"
        else:
            status="Ready for first SMS sign-in"
        contact_rows.append({"Project":project_label(p),"Client":p["client"],"Contact phone":p.get("phone") or "—","Portal access":status,
                             "Access expiry":deadline.astimezone(M.PROJECT_TIMEZONE).strftime("%b %d, %Y %I:%M %p %Z") if deadline else "15 days after completion" if M.active(p) else "Ended"})
    if contact_rows:
        table(contact_rows)
        if st.button("Open projects to manage client contact access"):
            go("Projects")
    else:
        st.info("Create a project with a client contact number to enable client access.")
    with st.expander("Add or link a staff user",expanded=True):
        operation=st.radio("Account method",["Create phone OTP account","Link existing Supabase identity"],horizontal=True)
        choices=["employee"]+(["admin"] if owner and operation=="Link existing Supabase identity" else [])
        role=st.selectbox("Account role",choices,format_func=str.title,key="access_new_role_"+operation)
        legacy_candidates=[u for u in users if not u.get("authId") and u["role"]==role and not u.get("isOwner")]
        legacy=st.selectbox("Legacy account to preserve (optional)",["New account"]+[u["id"] for u in legacy_candidates],
            format_func=lambda x:x if x=="New account" else next(u["name"]+" · "+u.get("email","") for u in legacy_candidates if u["id"]==x),
            key="access_legacy_"+role+operation)
        pids=[p["id"] for p in raw_state["projects"] if M.active(p)]
        with st.form("access_register_"+role+operation):
            name=st.text_input("User name",value=next((u["name"] for u in legacy_candidates if u["id"]==legacy),""))
            address=st.text_input("Verified email" if role=="admin" else "Registered mobile phone",placeholder="name@company.ca" if role=="admin" else "+1 613 555 0100")
            auth_uid=st.text_input("Supabase Auth user UUID") if operation=="Link existing Supabase identity" else ""
            assigned=st.multiselect("Assigned active projects",pids,default=[pid for pid in next((u.get("projectIds",[]) for u in legacy_candidates if u["id"]==legacy),[]) if pid in pids],
                format_func=lambda x:project_label(M.project_by_id(raw_state,x))) if role!="admin" else []
            verified=st.checkbox("I have confirmed this person's contact details and authorization.") 
            submit=st.form_submit_button("Add user",type="primary")
        if submit:
            created_id=None
            try:
                if not verified:
                    raise ValueError("Confirm the intended user and contact details.")
                legacy_id=None if legacy=="New account" else legacy
                if role=="admin":
                    expected=address.strip().lower()
                    if "@" not in expected:
                        raise ValueError("Enter the verified administrator email.")
                else:
                    expected=M.canonical_phone(address)
                if operation=="Create phone OTP account":
                    # Validate before calling the external provider; no duplicate or unassigned identities.
                    probe={"id":M.canonical_auth_id("00000000-0000-4000-8000-000000000000"),"phone":expected}
                    M.register_managed_user(copy.deepcopy(raw_state),actor_id,name,role,probe,assigned,legacy_id)
                    identity=AUTH.create_phone_user(expected)
                    created_id=identity["id"]
                else:
                    identity=AUTH.lookup_user(auth_uid)
                if (identity["email"] if role=="admin" else identity["phone"])!=expected:
                    raise ValueError("The Supabase identity does not match the specified contact details.")
                ok,_=write(lambda s:M.register_managed_user(s,actor_id,name,role,identity,assigned,legacy_id),"User registered. Share the app link through a trusted channel.")
                if ok:st.rerun()
                elif created_id:
                    st.warning("Phone identity was created, but the workspace save failed. Link that identity instead of recreating it.")
                    st.code(created_id)
            except ValueError as exc:
                st.error(str(exc))
                if created_id:st.code(created_id)
            except Exception:
                st.error("The provider could not create or verify this identity. Check Supabase, and use Link existing identity if the account already exists.")
                if created_id:st.code(created_id)
        st.caption("New administrators must first be created and email-verified in Supabase. Only the owner can link them. Employees verify by SMS on first sign-in. Clients use the approved phone in their project; do not register them here.")
    editable=[u for u in users if u.get("authId") and not u.get("isOwner") and u["id"]!=actor_id and (u["role"]!="admin" or owner)]
    if editable:
        with st.expander("Edit assignments or revoke access"):
            target=st.selectbox("User",[u["id"] for u in editable],format_func=lambda x:next(u["name"]+" · "+u["role"] for u in editable if u["id"]==x))
            person=next(u for u in editable if u["id"]==target)
            with st.form("access_edit_"+target):
                new_name=st.text_input("Name",person["name"])
                pids=[p["id"] for p in raw_state["projects"]]
                if person["role"]=="client":
                    projects=M.effective_user(raw_state,person).get("projectIds",[])
                    st.write("Client projects are automatically determined by the confirmed project contact number.")
                    st.caption(", ".join(project_label(M.project_by_id(raw_state,pid)) for pid in projects) or "No active projects")
                elif person["role"]=="employee":
                    projects=st.multiselect("Assigned projects",pids,default=[pid for pid in person.get("projectIds",[]) if pid in pids],format_func=lambda x:project_label(M.project_by_id(raw_state,x)))
                else:
                    projects=[]
                enabled=st.checkbox("Account enabled",value=person["active"])
                submit=st.form_submit_button("Save access changes",type="primary")
            if submit:
                success_rerun(write(lambda s:M.update_managed_user(s,actor_id,target,new_name,projects,enabled),"User access updated.")[0])
            st.caption("Revoking access blocks subsequent server requests and refreshes. Files already downloaded cannot be recalled.")
    with st.expander("Change my administrator password"):
        with st.form("change_admin_password",clear_on_submit=True):
            old_password=st.text_input("Current password",type="password")
            new_password=st.text_input("New password (12+ characters)",type="password")
            confirm_password=st.text_input("Confirm new password",type="password")
            change=st.form_submit_button("Change password",type="primary")
        if change:
            if len(new_password)<12 or new_password!=confirm_password or new_password==old_password:
                st.error("Use a new unique password with at least 12 characters and matching confirmation.")
            else:
                try:
                    AUTH.change_password(SS["sw_tokens"],old_password,new_password)
                except Exception:
                    st.error("Password change was not confirmed. Check your current password or contact your identity administrator.")
                else:
                    write(lambda s:M.access_audit(s,current_user,"Administrator password changed"),"")
                    A.clear_auth(AUTH,SS)
                    SS["sw_password_changed"]=True
                    st.rerun()
    st.subheader("Access and work activity")
    logs=raw_state.get("accessAudit",[])
    if logs:
        table([{"Time":notification_time(n["at"]),"User":n["actorName"],"Role":n["role"],"Action":n["action"],"Details":n.get("detail",""),"Project":n.get("projectId","")} for n in logs[:200]])
    else:
        st.info("No recorded activity yet.")


def settings_page():
    header("Company settings","Update the business and payment details used in new document revisions.")
    c=raw_state["company"]
    with st.form("company"):
        a,b=st.columns(2)
        name=a.text_input("Company name",c["name"]);phone=b.text_input("Phone",c["phone"])
        email=a.text_input("Email",c["email"]);hst=b.text_input("HST registration number",c["hst"])
        address=st.text_input("Company address",c["address"]);payment=st.text_input("Payment methods",c["payment"])
        submit=st.form_submit_button("Save company details",type="primary")
    if submit:
        def update(s):
            if not name.strip():raise ValueError("Company name is required.")
            s["company"]={"name":name,"phone":phone,"email":email,"hst":hst,"address":address,"payment":payment}
        success_rerun(write(update,"Company details saved.")[0])
    st.subheader("Standard contract terms")
    st.caption("These editable clauses are copied into newly created agreements. Existing contracts and revisions do not change when the template is updated.")
    with st.expander("Edit reusable terms and conditions"):
        template_tag="company_template_"+str(raw_state.get("revision",0))
        if st.button("Load revised Stoneway default terms for review",key=template_tag+"_load_default"):
            SS[template_tag+"_clause_rows"]=[{"id":M.uid(),**copy.deepcopy(t)} for t in M.DEFAULT_CONTRACT_TERMS]
            st.rerun()
        terms=clause_editor(M.contract_template(raw_state),template_tag)
        if st.button("Save contract terms template",type="primary"):
            def update_terms(state):
                M.validate_contract_terms(terms)
                state["contractTemplate"]=copy.deepcopy(terms)
            success_rerun(write(update_terms,"Standard contract terms saved.")[0])
    st.subheader("Workspace backup")
    backup=copy.deepcopy(raw_state);backup.pop("users",None)
    st.download_button("Export records (JSON)",json.dumps(backup,ensure_ascii=False,separators=(",",":")),file_name=f"stoneway-backup-{M.today()}.json",mime="application/json")
    if not SHARED:
        st.warning("Demo data is per browser session. This is NOT live shared storage or real account authentication.")
        with st.expander("Restore a previous demo backup"):
            st.caption("Restore a Stoneway export after an app update. Older projects without a recorded creation date receive an ID using the year of first assignment. Do not use this demo for confidential client data.")
            restored=st.file_uploader("Workspace JSON export",type=["json"],key="restore_demo_json",max_upload_size=M.WORKSPACE_MAX//(1024*1024))
            ready=st.checkbox("Replace the current demo workspace with the uploaded backup.",key="confirm_demo_restore")
            if st.button("Restore demo backup",disabled=not(restored and ready)):
                try:
                    SS["demo_workspace"]=M.restore_demo_backup(restored.getvalue())
                    SS.pop("editing",None);SS["flash"]="Workspace restored, including the original quotation revisions."
                    go("Overview")
                except (ValueError,TypeError) as exc:
                    st.error(str(exc))
        if st.button("Reset sample data"):
            SS["ask_reset"]=True
        if SS.get("ask_reset") and st.button("Confirm reset demo"):
            SS["demo_workspace"]=M.seed();SS.pop("ask_reset",None);go("Overview")
        return
    if MANAGED:
        if current_user.get("isOwner") and not raw_state["projects"] and not raw_state["docs"]:
            with st.expander("Import existing business records (one-time, owner only)"):
                st.caption("Import an earlier Stoneway JSON records export into this empty workspace. No former passwords, account roles or login credentials are imported.")
                backup_upload=st.file_uploader("Stoneway JSON record export",type=["json"],key="managed_business_import",max_upload_size=M.WORKSPACE_MAX//(1024*1024))
                confirmed=st.checkbox("Import these records into my empty managed workspace.")
                if st.button("Import business records",disabled=not(backup_upload and confirmed),type="primary"):
                    success_rerun(_commit(lambda s:M.import_business_backup(s,backup_upload.getvalue(),actor_id),"Business records imported.",notify_changes=False)[0])
        st.info("Manage users and project access from Users & Access.")
        return
    st.subheader("Employee and client access")
    st.caption("Accounts are managed here. Share credentials securely; the application does not send an invitation email.")
    table([{"Name":u["name"],"Email":u["email"],"Role":u["role"],"Active":u["active"],"Projects":", ".join(M.project_by_id(raw_state,p)["name"] for p in u["projectIds"] if M.project_by_id(raw_state,p))} for u in raw_state["users"]])
    with st.expander("Create employee or client account"):
        with st.form("new_user",clear_on_submit=True):
            name=st.text_input("Account name");email=st.text_input("Account email");password=st.text_input("Temporary password (12+ characters)",type="password")
            new_role=st.selectbox("Role",["employee","client"])
            project_ids=st.multiselect("Projects (client accounts only)",[p["id"] for p in raw_state["projects"] if M.active(p)],format_func=lambda x:project_label(M.project_by_id(raw_state,x)))
            submit=st.form_submit_button("Create account",type="primary")
        if submit:
            success_rerun(write(lambda s:M.add_user(s,name,email,password,new_role,project_ids if new_role=="client" else []),"Account created.")[0])
    others=[u for u in raw_state["users"] if u["role"]!="admin" and u["active"]]
    if others:
        with st.expander("Disable account / revoke access"):
            who=st.selectbox("Account",[u["id"] for u in others],format_func=lambda x:next(u["email"] for u in others if u["id"]==x))
            confirm=st.checkbox("Confirm revocation")
            if st.button("Disable account",disabled=not confirm):
                def disable(s):next(u for u in s["users"] if u["id"]==who)["active"]=False
                success_rerun(write(disable,"Account disabled.")[0])


# Route
if page=="Overview":overview()
elif page=="Projects":projects_page()
elif page=="Schedule":schedule_page()
elif page=="Notifications" and admin:notifications_page()
elif page=="File approvals" and admin:file_approvals_page()
elif page in {"Quotes","Contracts","Invoices"} and admin:docs_page({"Quotes":"Quote","Contracts":"Contract","Invoices":"Invoice"}[page])
elif page=="Payments" and admin:payments_page()
elif page=="Users & Access" and admin:users_access_page()
elif page=="Company settings" and admin:settings_page()
else:projects_page()
