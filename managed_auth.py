"""Supabase-managed identity. Tokens stay in the current server-side Streamlit session.

Provider clients are created per operation, never globally cached or shared.
The workspace's own server-side account records determine authorization.
"""
from contextlib import contextmanager
from urllib.parse import urlparse
import stoneway_data as M

STONEWAY_RELEASE="11.2"


class ManagedAuth:
    def __init__(self,url,key,admin_key):
        endpoint=urlparse(str(url).strip())
        if endpoint.scheme!="https" or not endpoint.hostname or endpoint.username or endpoint.password or endpoint.query or endpoint.fragment or endpoint.path not in ("","/"):
            raise ValueError("Configure an HTTPS Supabase project URL.")
        if not key or not admin_key or key==admin_key:
            raise ValueError("Configure separate Supabase publishable and server-only secret keys.")
        self.url=str(url).rstrip("/")
        self.key=str(key)
        self.admin_key=str(admin_key)

    @contextmanager
    def _client(self,admin=False):
        import httpx
        from supabase import ClientOptions,create_client
        with httpx.Client(timeout=15,trust_env=False) as http:
            c=create_client(self.url,self.admin_key if admin else self.key,
                options=ClientOptions(auto_refresh_token=False,persist_session=False,httpx_client=http))
            yield c.auth

    @staticmethod
    def _tokens(session):
        if not session or not session.access_token or not session.refresh_token:
            raise ValueError("No verified sign-in session was returned.")
        return {"access":session.access_token,"refresh":session.refresh_token}

    def _restore(self,auth,tokens):
        response=auth.set_session(tokens["access"],tokens["refresh"])
        if not response.session:
            raise ValueError("Your session expired.")
        return response.session

    @staticmethod
    def _identity(user):
        phone=str(user.phone or "")
        return {"id":M.canonical_auth_id(user.id),"email":str(user.email or "").lower(),
          "phone":M.canonical_phone(phone,provider=True) if phone else "",
          "emailConfirmed":bool(user.email_confirmed_at),"phoneConfirmed":bool(user.phone_confirmed_at)}

    def login_email(self,email,password):
        with self._client() as auth:
            response=auth.sign_in_with_password({"email":email,"password":password})
            return self._tokens(response.session)

    def send_phone_code(self,phone):
        with self._client() as auth:
            auth.sign_in_with_otp({"phone":phone,"options":{"should_create_user":False}})

    def verify_phone(self,phone,code):
        with self._client() as auth:
            response=auth.verify_otp({"phone":phone,"token":code,"type":"sms"})
            return self._tokens(response.session)

    def inspect(self,tokens):
        with self._client() as auth:
            session=self._restore(auth,tokens)
            # AAL and AMR are read only AFTER the provider verifies this exact JWT.
            response=auth.get_user(session.access_token)
            if not response or not response.user:
                raise ValueError("Identity verification failed.")
            identity=self._identity(response.user)
            level=auth.mfa.get_authenticator_assurance_level()
            methods={method.method for method in level.current_authentication_methods}
            factors=[f for f in (response.user.factors or []) if f.factor_type=="totp" and f.status=="verified"]
            identity.update(aal=level.current_level,passwordAuth="password" in methods,otpAuth="otp" in methods,
                totpVerified=bool(factors),totpFactors=[{"id":str(f.id),"name":f.friendly_name or "Authenticator"} for f in factors])
            return identity,self._tokens(auth.get_session())

    def enroll_totp(self,tokens):
        with self._client() as auth:
            self._restore(auth,tokens)
            factors=auth.mfa.list_factors()
            if factors.totp:
                raise ValueError("An authenticator is already enrolled.")
            # Clean up only unverified enrollment attempts, never verified factors.
            for f in factors.all:
                if f.factor_type=="totp" and f.status=="unverified":
                    auth.mfa.unenroll({"factor_id":f.id})
            result=auth.mfa.enroll({"factor_type":"totp","friendly_name":"Stoneway","issuer":"Stoneway"})
            if not result.totp:
                raise ValueError("Authenticator enrollment unavailable.")
            return {"id":str(result.id),"secret":result.totp.secret,"uri":result.totp.uri},self._tokens(auth.get_session())

    def verify_totp(self,tokens,factor_id,code):
        with self._client() as auth:
            self._restore(auth,tokens)
            auth.mfa.challenge_and_verify({"factor_id":factor_id,"code":code})
            return self._tokens(auth.get_session())

    def change_password(self,tokens,current_password,new_password):
        with self._client() as auth:
            self._restore(auth,tokens)
            auth.update_user({"password":new_password,"current_password":current_password})

    def sign_out(self,tokens):
        with self._client() as auth:
            self._restore(auth,tokens)
            auth.sign_out({"scope":"local"})

    def create_phone_user(self,phone):
        with self._client(admin=True) as auth:
            result=auth.admin.create_user({"phone":phone,"phone_confirm":False})
            return self._identity(result.user)

    def lookup_user(self,auth_id):
        with self._client(admin=True) as auth:
            result=auth.admin.get_user_by_id(M.canonical_auth_id(auth_id))
            return self._identity(result.user)


def clear_auth(auth,ss):
    tokens=ss.get("sw_tokens")
    if tokens:
        try:
            auth.sign_out(tokens)
        except Exception:
            pass
    ss.clear()


def managed_sign_in(store,state,auth,owner_id,owner_email):
    """Return only after provider verification, MFA (admin), and local authorization."""
    import time
    import streamlit as st
    from io import BytesIO
    from documents import logo_bytes
    ss=st.session_state

    def failed():
        count=ss.get("sw_attempts",0)+1
        ss["sw_attempts"]=count
        if count>=6:
            ss["sw_attempts"]=0
            ss["sw_lock_until"]=time.time()+300
        st.error("Sign-in could not be verified. Check your details or contact your administrator.")

    def locked():
        if time.time()<ss.get("sw_lock_until",0):
            st.warning("Too many attempts. Try again in five minutes.")
            st.stop()

    if ss.get("sw_tokens") and (time.time()-ss.get("sw_started",0)>12*3600 or time.time()-ss.get("sw_activity",0)>30*60):
        clear_auth(auth,ss)
        st.rerun()

    if "sw_tokens" not in ss:
        st.image(logo_bytes(),width=320)
        st.title("Stoneway Operations")
        st.caption("Sign in with your registered account.")
        if ss.pop("sw_password_changed",False):
            st.success("Password changed. Sign in again using your new password.")
        locked()
        mode=st.radio("Sign-in method",["Administrator email","Employee / client phone"],horizontal=True,key="sw_login_method")
        if mode=="Administrator email":
            with st.form("sw_email_login",clear_on_submit=True):
                email=st.text_input("Email").strip().lower()
                password=st.text_input("Password",type="password")
                submit=st.form_submit_button("Sign in",type="primary")
            if submit:
                permitted=email==owner_email or any(u.get("active") and u.get("authId") and u["role"]=="admin" and u.get("email")==email for u in state["users"])
                try:
                    if not permitted:
                        raise ValueError("not registered")
                    ss["sw_tokens"]=auth.login_email(email,password)
                    ss["sw_method"]="email"
                    ss["sw_started"]=ss["sw_activity"]=time.time()
                    st.rerun()
                except Exception:
                    failed()
        else:
            with st.form("sw_phone_login",clear_on_submit=False):
                phone=st.text_input("Mobile phone number",placeholder="+1 613 555 0100")
                send=st.form_submit_button("Send verification code",type="primary")
            if send:
                if time.time()-ss.get("sw_sms_last",0)<60:
                    st.warning("Wait 60 seconds before requesting another code.")
                else:
                    ss["sw_sms_last"]=time.time()
                    try:
                        number=M.canonical_phone(phone)
                        ss["sw_pending_phone"]=number
                        if M.phone_login_allowed(state,number):
                            # Provision only an explicitly authorized contact, with public signup disabled.
                            # Duplicate provider identities can already exist after an interrupted request.
                            if not M.phone_account(state,number):
                                try:
                                    auth.create_phone_user(number)
                                except Exception:
                                    pass
                            auth.send_phone_code(number)
                        st.info("If this number is registered and delivery is available, you will receive a verification code.")
                    except Exception:
                        st.info("If this number is registered and delivery is available, you will receive a verification code.")
            pending=ss.get("sw_pending_phone")
            if pending:
                with st.form("sw_otp_login",clear_on_submit=True):
                    code=st.text_input("Six-digit verification code",max_chars=6,type="password")
                    verify=st.form_submit_button("Verify code",type="primary")
                if verify:
                    allowed=M.phone_login_allowed(state,pending)
                    try:
                        if not allowed or len(code)!=6 or not code.isascii() or not code.isdigit():
                            raise ValueError("invalid")
                        ss["sw_tokens"]=auth.verify_phone(pending,code)
                        ss["sw_method"]="phone"
                        ss["sw_started"]=ss["sw_activity"]=time.time()
                        ss.pop("sw_pending_phone",None)
                        st.rerun()
                    except Exception:
                        failed()
        st.caption("Clients sign in with the mobile number approved on their project. Employees and administrators must be registered by Stoneway.")
        st.stop()

    try:
        identity,tokens=auth.inspect(ss["sw_tokens"])
        ss["sw_tokens"]=tokens
    except Exception:
        ss.clear()
        st.error("Your session could not be verified. Please sign in again.")
        if st.button("Return to sign in"):
            st.rerun()
        st.stop()

    method=ss.get("sw_method")
    user=M.managed_user(state,identity,method,require_mfa=False)
    candidate=M.is_owner_candidate(identity,method,owner_id,owner_email,require_mfa=False)
    contact_candidate=M.can_link_contact_client(state,identity,method)
    if not user and not candidate and not contact_candidate:
        clear_auth(auth,ss)
        st.error("This identity is not authorized for Stoneway. Contact your administrator.")
        if st.button("Return to sign in"):
            st.rerun()
        st.stop()
    admin=bool(candidate or (user and user["role"]=="admin"))
    if admin and not (identity.get("aal")=="aal2" and identity.get("totpVerified")):
        st.image(logo_bytes(),width=320)
        st.title("Administrator verification")
        if st.button("Cancel and sign out"):
            clear_auth(auth,ss);st.rerun()
        locked()
        factors=identity["totpFactors"]
        if factors:
            ss.pop("sw_enrollment",None)
            fid=st.selectbox("Authenticator", [f["id"] for f in factors],
                             format_func=lambda x:next(f["name"] for f in factors if f["id"]==x))
        else:
            st.write("Enroll an authenticator app before entering the administrator workspace.")
            if "sw_enrollment" not in ss:
                if st.button("Set up authenticator",type="primary"):
                    try:
                        ss["sw_enrollment"],ss["sw_tokens"]=auth.enroll_totp(ss["sw_tokens"])
                        st.rerun()
                    except Exception:
                        st.error("Could not enroll an authenticator. Contact your administrator.")
                st.stop()
            enrolled=ss["sw_enrollment"];fid=enrolled["id"]
            try:
                import qrcode
                img=qrcode.make(enrolled["uri"]);out=BytesIO();img.save(out,format="PNG")
                st.image(out.getvalue(),width=210)
            except Exception:
                pass
            st.caption("Scan with an authenticator app, or enter this setup key manually. Keep it private.")
            st.code(enrolled["secret"])
        with st.form("sw_mfa_verify",clear_on_submit=True):
            code=st.text_input("Authenticator code",max_chars=6,type="password")
            verify=st.form_submit_button("Verify authenticator",type="primary")
        if verify:
            try:
                if len(code)!=6 or not code.isascii() or not code.isdigit():
                    raise ValueError("invalid")
                ss["sw_tokens"]=auth.verify_totp(ss["sw_tokens"],fid,code)
                ss.pop("sw_enrollment",None)
                ss["sw_attempts"]=0
                st.rerun()
            except Exception:
                failed()
        st.stop()

    # Recheck stored role after the second factor and bootstrap only the configured owner.
    if ss.get("sw_logged_uid")!=identity["id"]:
        for attempt in range(3):
            try:
                state=store.load_with_project_codes()
                before=state["revision"]
                if candidate and not any(u.get("isOwner") for u in state["users"]):
                    M.bootstrap_owner(state,identity,method,owner_id,owner_email)
                user=M.managed_user(state,identity,method)
                if not user and M.can_link_contact_client(state,identity,method):
                    M.link_contact_client(state,identity,method)
                    user=M.managed_user(state,identity,method)
                if not user:
                    raise ValueError("Your Stoneway account is not authorized.")
                M.access_audit(state,user,"Signed in","Authenticator MFA" if admin else "SMS one-time code")
                state=store.save(state,before)
                ss["sw_logged_uid"]=identity["id"]
                ss["sw_attempts"]=0;ss["sw_lock_until"]=0
                ss["nav_epoch"]=ss.get("nav_epoch",0)+1
                break
            except ValueError as exc:
                if "Another administrator updated" in str(exc) and attempt<2:
                    continue
                st.error("Account access could not be established. Contact your administrator.")
                if st.button("Sign out"):
                    clear_auth(auth,ss);st.rerun()
                st.stop()
            except Exception:
                st.error("Workspace unavailable. Try again later.")
                if st.button("Retry"):
                    st.rerun()
                st.stop()
    user=M.managed_user(state,identity,method)
    if not user or state.get("authMode")!="managed":
        clear_auth(auth,ss)
        st.error("Your access has been revoked. Contact your administrator.")
        if st.button("Return to sign in"):
            st.rerun()
        st.stop()
    ss["sw_activity"]=time.time()
    return state,user
