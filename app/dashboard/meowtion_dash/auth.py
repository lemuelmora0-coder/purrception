"""Sign-in: read the login cookie that account.html set, resolve who the viewer is, and
render the signed-in header (or the sign-in gate). All cookie / JWT handling lives here, so
the rest of the app just calls require_session() and gets (uid, token, is_demo).

Trust comes from the database rules, not this code: a real token reads only its owner; the
demo account is world-readable but write-locked, so the demo is genuinely read-only.
"""
import base64
import html
import json
import time

import streamlit as st
import extra_streamlit_components as stx

_ACCOUNT_URL = "app/static/account.html"


def _jwt_payload(t):
    body = t.split(".")[1]
    body += "=" * (-len(body) % 4)
    return json.loads(base64.urlsafe_b64decode(body))


def _account_link(label, url=_ACCOUNT_URL):
    # A raw <a target="_self"> navigates in the SAME tab (st.link_button / markdown links force
    # a new tab). Uses centralized Purrception primary link button class.
    st.markdown(
        f'<a href="{url}" target="_self" class="pr-link-btn-pri">{label}</a>',
        unsafe_allow_html=True,
    )


def _signed_in_header(claims):
    uid = claims.get("user_id") or claims.get("sub")
    # Streamlit auto-linkifies a bare "name@domain" into a mailto: link; a zero-width space after
    # the "@" breaks that pattern (invisible) while the email still reads normally.
    email = html.escape(str(claims.get("email", uid))).replace("@", "@​")   # escape + ZWSP stops mailto auto-link
    btn = ("display:inline-flex;align-items:center;justify-content:center;padding:0.44rem 0.95rem;"
           "border:1px solid var(--pr-line);border-radius:8px;background:var(--pr-card);"
           "color:var(--pr-ink);text-decoration:none;font-weight:700;font-size:0.82rem;white-space:nowrap;")
    st.markdown(
        '<div style="display:flex;align-items:center;gap:0.6rem;margin:0 0 0.75rem;flex-wrap:wrap;">'
        f'<span style="flex:1;color:var(--pr-muted);font-size:0.9rem;">Signed in as <strong style="color:var(--pr-ink-hi);font-weight:700;">{email}</strong></span>'
        f'<a href="{_ACCOUNT_URL}" target="_self" style="{btn}">Manage devices</a>'
        f'<a href="{_ACCOUNT_URL}?logout=1" target="_self" style="{btn}">Log out</a>'
        '</div>',
        unsafe_allow_html=True,
    )
    return uid


def session_email(token, uid):
    """Return the signed-in user's email from the JWT (or uid fallback)."""
    if not token:
        return "Demo account (read-only)"
    try:
        claims = _jwt_payload(token)
        return str(claims.get("email") or uid)
    except Exception:
        return str(uid)


def require_session(show_header=True):
    """Resolve the viewer and optionally render the signed-in header. Returns (uid, token, is_demo).

    Signed out, this renders the sign-in gate and calls st.stop() (never returns).
    """
    cookies = stx.CookieManager().get_all() or {}
    if cookies:
        st.session_state["_cookie_tries"] = 0
    elif st.session_state.get("_cookie_tries", 0) < 15:   # up to ~3 s
        st.session_state["_cookie_tries"] = st.session_state.get("_cookie_tries", 0) + 1
        st.info("Loading…")
        time.sleep(0.2)
        st.rerun()

    token = cookies.get("mtoken")
    demo_uid = cookies.get("mdemo")

    if token:
        claims = _jwt_payload(token)
        uid = claims.get("user_id") or claims.get("sub")
        if show_header:
            _signed_in_header(claims)
        return uid, token, False

    if demo_uid:
        if show_header:
            st.markdown(
                '<div style="display:flex;align-items:center;justify-content:space-between;padding:0.5rem 0.95rem;'
                'background:var(--pr-surface);border:1px solid var(--pr-line);border-radius:10px;'
                'margin-bottom:0.75rem;font-size:0.85rem;color:var(--pr-ink);">'
                '<span><strong>Demo Mode</strong> · Read-only live dataset</span>'
                f'<a href="{_ACCOUNT_URL}" target="_self" style="color:var(--pr-teal-hi);font-weight:700;text-decoration:none;">Exit demo</a>'
                '</div>',
                unsafe_allow_html=True,
            )
        return demo_uid, None, True

    # Not signed in: show a reliable sign-in link (a meta-refresh redirect loops on Community Cloud).
    st.warning("Please sign in to view your dashboard.")
    _account_link("Sign in")
    st.stop()
