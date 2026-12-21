"""Purrception Monitoring Command Center with categorized Mini-Rail Sidebar:
  MONITORING: Overview | Activity Analytics | Health Watch | Activity History
  MANAGEMENT: Cat Profiles | Devices & Pairing | Model Management
  SYSTEM:     Alerts & Notifications | Settings | Account
"""
import html

import streamlit as st

import meowtion_dash as mw
import dashboard_view

mw.configure_page()        # set_page_config — must be the FIRST Streamlit call
mw.inject_theme_css()      # apply Light / Dark design tokens + sidebar rail CSS

# Resolve session without cluttering the canvas
uid, token, is_demo = mw.require_session(show_header=False)

# Cached read of the owner's data
status, data = mw.fetch(uid, token)
cats = mw.list_cats(data)                          # [(name, cat_id), ...]

# Active cat selection (persisted across pages)
default_cat = cats[0][0] if cats else None
if default_cat and st.session_state.get("pr_cat") not in [n for n, _ in cats]:
    st.session_state["pr_cat"] = default_cat
selected = st.session_state.get("pr_cat", default_cat)


def _filtered_df(src_data, cat_filter=None):
    target = selected if cat_filter is None else cat_filter
    hdf = mw.activity_dataframe(src_data, mw.model_labels(src_data))
    if target is not None:
        hdf = hdf[hdf["cat"] == target]
    return hdf


def _collect_smart_alerts(src_data, df_cur, is_online, status_lbl):
    """Build categorized Smart Notifications: device disconnects, low battery, habit shifts, incomplete data."""
    alerts = []
    if not is_online and cats:
        alerts.append(("danger", "Device Offline", f"Collar is currently disconnected ({status_lbl}). Displayed state is historical."))
    for rec in mw.iter_cats(src_data or {}):
        if selected and rec["name"] != selected:
            continue
        batt = (rec.get("current") or {}).get("battery")
        if isinstance(batt, (int, float)) and batt < 25:
            alerts.append(("danger", "Low Collar Battery", f"{rec['name']}'s collar battery is at {batt}%. Recharge soon."))
    if not df_cur.empty:
        for s in mw.health_signals(df_cur):
            if s["change_pct"] is not None and abs(s["change_pct"]) >= 30:
                direction = "up" if s["change_pct"] > 0 else "down"
                alerts.append(("warn", "Behavioral Shift", f"{s['activity']} is {direction} {abs(s['change_pct']):.0f}% vs rolling baseline."))
        rri_snap = mw.release_readiness_index(df_cur)
        for fl in rri_snap.get("flags", []):
            alerts.append(("warn", "Readiness Flag", fl))
        if rri_snap["n_days"] < 4:
            alerts.append(("info", "Building Baseline", f"Only {rri_snap['n_days']} day(s) logged — collect 4+ days for stable baseline comparisons."))
    return alerts


# Compute synced status + smart notifications with unread tracking
nav_label, nav_online = mw.live_status_summary(data, only_cat=selected)
_cur_df = _filtered_df(data)
_smart_alerts = _collect_smart_alerts(data, _cur_df, nav_online, nav_label)

# Track which alert signatures have already been seen; opening Alerts clears count to 0,
# and any brand-new alert signature automatically increments the unread badge.
st.session_state.setdefault("pr_seen_alerts", set())
if st.session_state.get("pr_nav") == "Alerts & Notifications":
    st.session_state["pr_seen_alerts"] = set(st.session_state["pr_seen_alerts"]) | set(_smart_alerts)
_unread_alerts = [a for a in _smart_alerts if a not in st.session_state["pr_seen_alerts"]]
_unread_count = len(_unread_alerts)

# Categorized Collapsible Mini-Rail Sidebar
active_tab = mw.render_sidebar_nav(active_cat=selected, alert_count=_unread_count)

# Compact Top Utility Header Bar (with Material icons & unread-aware Alerts)
_email_raw = mw.session_email(token, uid)
_email_safe = html.escape(_email_raw).replace("@", "@\u200b")
_initials = "".join(ch for ch in _email_raw.split("@")[0][:2].upper() if ch.isalnum()) or "PR"
_role_lbl = "Read-only demo session" if is_demo else "Researcher account"
_pill_cls = "pr-status-ok" if nav_online else "pr-status-off"
_dot_cls = "pr-dot-live" if nav_online else "pr-dot-off"
_sub_txt = (
    f"Prionailurus javanensis Proxy · Subject: {selected}"
    if selected
    else "Philippine Leopard Cat (Prionailurus javanensis) Release-Readiness"
)

hdr_l, hdr_n, hdr_s, hdr_a = st.columns([3.5, 1.15, 0.95, 1.05], vertical_alignment="center")
with hdr_l:
    st.markdown(
        '<div style="display:flex;align-items:center;gap:.7rem;flex-wrap:wrap;padding:.1rem 0 .25rem;">'
        f'<div class="pr-page-title">{html.escape(active_tab)}</div>'
        f'<span class="pr-status {_pill_cls}"><span class="{_dot_cls}"></span>{html.escape(nav_label)}</span>'
        f'<span class="pr-page-sub">{html.escape(_sub_txt)}</span>'
        '</div>',
        unsafe_allow_html=True,
    )
with hdr_n:
    notif_lbl = f"Alerts ({_unread_count})" if _unread_count > 0 else "Alerts"
    notif_icon = ":material/notifications_active:" if _unread_count > 0 else ":material/notifications:"
    with st.popover(notif_lbl, icon=notif_icon, use_container_width=True):
        st.markdown(
            '<div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:.45rem;">'
            '<div class="pr-kicker">Smart Notifications</div>'
            f'<span class="pr-status {"pr-status-warn" if _unread_count else "pr-status-ok"}">'
            f'{_unread_count} unread</span>'
            '</div>',
            unsafe_allow_html=True,
        )
        if _smart_alerts:
            for sev, title, msg in _smart_alerts[:5]:
                is_new = (sev, title, msg) not in st.session_state["pr_seen_alerts"]
                cls = "pr-alert-off" if sev == "danger" else ("pr-alert-warn" if sev == "warn" else "")
                new_dot = '<span style="color:var(--pr-marigold);font-weight:800;margin-right:.3rem;">●</span>' if is_new else ""
                st.markdown(f'<div class="pr-alert {cls}">{new_dot}<strong>{html.escape(title)}:</strong> {html.escape(msg)}</div>', unsafe_allow_html=True)
            b1, b2 = st.columns(2, gap="small")
            with b1:
                if st.button("Mark read", icon=":material/done_all:", key="pop_mark_read", use_container_width=True, disabled=(_unread_count == 0)):
                    st.session_state["pr_seen_alerts"] = set(st.session_state["pr_seen_alerts"]) | set(_smart_alerts)
                    st.rerun()
            with b2:
                if st.button("View all", icon=":material/open_in_new:", key="pop_open_alerts", use_container_width=True):
                    st.session_state["pr_seen_alerts"] = set(st.session_state["pr_seen_alerts"]) | set(_smart_alerts)
                    st.session_state["pr_nav"] = "Alerts & Notifications"
                    st.rerun()
        else:
            st.caption("All clear — no disconnections, low battery, or behavioral alerts.")
with hdr_s:
    if st.button("Settings", icon=":material/settings:", key="pr_top_settings", use_container_width=True):
        st.session_state["pr_nav"] = "Settings"
        st.rerun()
with hdr_a:
    with st.popover("Account", icon=":material/account_circle:", use_container_width=True):
        st.markdown(
            '<div class="pr-acc-head">'
            f'<div class="pr-acc-avatar">{html.escape(_initials)}</div>'
            '<div>'
            f'<div class="pr-acc-email">{_email_safe}</div>'
            f'<div class="pr-acc-role">{html.escape(_role_lbl)}</div>'
            '</div>'
            '</div>'
            '<a href="app/static/account.html" target="_self" class="pr-link-btn-pri pr-link-block">Manage Devices &amp; Sign Up</a>'
            '<a href="app/static/dev.html" target="_self" class="pr-link-btn pr-link-block">Dev &amp; Training Console</a>'
            '<a href="app/static/account.html?logout=1" target="_self" class="pr-link-btn pr-link-block">Log Out</a>',
            unsafe_allow_html=True,
        )

st.markdown('<div style="height:1px;background:var(--pr-line);margin:.15rem 0 .85rem;"></div>', unsafe_allow_html=True)


# ========================================================================= #
# MONITORING
# ========================================================================= #
if active_tab == "Overview":
    # Command-center above-the-fold layout: Hero + Recent Activity side-by-side
    left, right = st.columns([1.55, 1], gap="medium")
    with left:
        mw.live_view(uid, token, only_cat=selected, part="current", every=3)
    with right:
        mw.live_view(uid, token, only_cat=selected, part="recent", every=60)

    @st.fragment(run_every=120)
    def _overview_body():
        _, hdata = mw.fetch(uid, token)
        dashboard_view.render_overview(_filtered_df(hdata), hdata)

    _overview_body()

elif active_tab == "Activity Analytics":
    @st.fragment(run_every=120)
    def _activity_body():
        _, hdata = mw.fetch(uid, token)
        dashboard_view.render_activity(_filtered_df(hdata), hdata)

    _activity_body()

elif active_tab == "Release-Readiness":
    @st.fragment(run_every=120)
    def _health_body():
        _, hdata = mw.fetch(uid, token)
        dashboard_view.render_behavioral_assessment(_filtered_df(hdata), hdata)

    _health_body()

elif active_tab == "Activity History":
    dashboard_view.render_history(_filtered_df(data), data, only_cat=selected)


# ========================================================================= #
# MANAGEMENT
# ========================================================================= #
elif active_tab == "Cat Profiles":
    st.markdown(
        '<div class="pr-sec-header">'
        '<div class="pr-sec-code">Management</div>'
        '<div class="pr-sec-heading">Cat Profiles</div>'
        '<div class="pr-sec-desc">Switch between monitored subjects; each cat keeps independent activity records and behavioral baselines.</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    if not cats:
        st.markdown(
            '<div class="pr-card">'
            '<div class="pr-kicker">No profiles registered</div>'
            '<div class="pr-sec-desc" style="margin:.3rem 0 .8rem;">Pair a collar to create your first cat profile.</div>'
            '<a href="app/static/account.html" target="_self" class="pr-link-btn-pri">Pair Collar &amp; Create Profile</a>'
            '</div>',
            unsafe_allow_html=True,
        )
    else:
        if len(cats) > 1:
            names = [n for n, _ in cats]
            picked = st.segmented_control(
                "Active Subject",
                names,
                default=selected or names[0],
                selection_mode="single",
                key="pr_profiles_picker",
            )
            if picked and picked != selected:
                st.session_state["pr_cat"] = picked
                st.rerun()

        all_df = mw.activity_dataframe(data, mw.model_labels(data))
        cards = []
        for rec in mw.iter_cats(data or {}):
            cname = rec["name"]
            cdf = all_df[all_df["cat"] == cname] if not all_df.empty else all_df
            c_lbl, c_on = mw.live_status_summary(data, only_cat=cname)
            c_cls = "pr-status-ok" if c_on else "pr-status-off"
            active_tag = '<span class="pr-status pr-status-warn">Active View</span>' if cname == selected else ""
            batt = (rec.get("current") or {}).get("battery")
            batt_txt = f"Battery {batt}%" if isinstance(batt, (int, float)) else "Battery —"
            cards.append(
                '<div class="pr-card">'
                '<div style="display:flex;align-items:center;justify-content:space-between;gap:.6rem;flex-wrap:wrap;">'
                f'<div style="font-size:1.05rem;font-weight:800;color:var(--pr-ink-hi);">{html.escape(cname)}</div>'
                f'<div style="display:flex;gap:.4rem;align-items:center;">{active_tag}<span class="pr-status {c_cls}">{html.escape(c_lbl)}</span></div>'
                '</div>'
                f'<div class="pr-sec-desc" style="margin-top:.35rem;">{len(cdf)} recorded episodes · {html.escape(batt_txt)} · Gateway: {html.escape(str(rec.get("via") or "Direct"))}</div>'
                '</div>'
            )
        st.markdown("".join(cards), unsafe_allow_html=True)

        # Inline Rename Cat Profile form
        cat_recs = list(mw.iter_cats(data or {}))
        if cat_recs and not is_demo:
            with st.container(border=True):
                st.markdown(
                    '<div class="pr-chart-title">Rename cat profile</div>'
                    '<div class="pr-chart-desc">Update the display name shown across Overview, Release-Readiness, Analytics, and Research Reports.</div>',
                    unsafe_allow_html=True,
                )
                rc1, rc2, rc3 = st.columns([1.2, 1.8, 0.9], vertical_alignment="bottom")
                with rc1:
                    target_idx = st.selectbox(
                        "Cat to rename",
                        range(len(cat_recs)),
                        format_func=lambda i: cat_recs[i]["name"],
                        key="pr_rename_pick",
                    )
                target_rec = cat_recs[target_idx]
                with rc2:
                    new_cat_name = st.text_input(
                        "New name",
                        value=target_rec["name"],
                        max_chars=32,
                        key=f"pr_rename_input_{target_rec['id']}",
                    )
                with rc3:
                    if st.button("Save Name", type="primary", key="pr_rename_save", use_container_width=True):
                        ok, rmsg = mw.rename_cat(uid, token, target_rec["id"], target_rec["path"], new_cat_name)
                        if ok:
                            st.session_state["pr_cat"] = new_cat_name.strip()
                            st.success(rmsg)
                            st.rerun()
                        else:
                            st.error(rmsg)

        st.markdown('<a href="app/static/account.html" target="_self" class="pr-link-btn-pri">Manage Devices &amp; Pairing</a>', unsafe_allow_html=True)

elif active_tab == "Devices & Pairing":
    st.markdown(
        '<div class="pr-sec-header">'
        '<div class="pr-sec-code">Management</div>'
        '<div class="pr-sec-heading">Devices &amp; Pairing</div>'
        '<div class="pr-sec-desc">Monitor collar and base station connectivity, battery telemetry, and USB/BLE pairing.</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="pr-card">'
        '<div style="display:flex;align-items:center;justify-content:space-between;gap:.75rem;flex-wrap:wrap;margin-bottom:.75rem;">'
        '<div>'
        '<div style="font-size:1rem;font-weight:800;color:var(--pr-ink-hi);">Collar &amp; Base Station Fleet</div>'
        '<div class="pr-sec-desc">Provision WiFi over USB Web Serial or register nearby BLE collars in one click.</div>'
        '</div>'
        f'<span class="pr-status {_pill_cls}"><span class="{_dot_cls}"></span>{html.escape(nav_label)}</span>'
        '</div>'
        '<div style="display:flex;gap:.6rem;flex-wrap:wrap;">'
        '<a href="app/static/account.html" target="_self" class="pr-link-btn-pri">Open Device Pairing Portal</a>'
        '<a href="app/static/dev.html" target="_self" class="pr-link-btn">Open Hardware Telemetry Console</a>'
        '</div>'
        '</div>',
        unsafe_allow_html=True,
    )

elif active_tab == "Model Management":
    st.markdown(
        '<div class="pr-sec-header">'
        '<div class="pr-sec-code">Management</div>'
        '<div class="pr-sec-heading">Edge-AI Model Management</div>'
        '<div class="pr-sec-desc">Inspect active on-device classification labels, record labeled training clips, and trigger retraining.</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    labels = mw.model_labels(data)
    pills = "".join(f'<span class="pr-status pr-status-mut" style="margin:.15rem;">{html.escape(str(lbl))}</span>' for lbl in labels) if labels else '<span class="pr-sec-desc">No custom model labels synced yet.</span>'
    st.markdown(
        '<div class="pr-card">'
        '<div class="pr-kicker">Active classification classes</div>'
        f'<div style="display:flex;flex-wrap:wrap;gap:.35rem;margin:.55rem 0 1rem;">{pills}</div>'
        '<a href="app/static/dev.html" target="_self" class="pr-link-btn-pri">Open Record &amp; Retrain Console</a>'
        '</div>',
        unsafe_allow_html=True,
    )


# ========================================================================= #
# SYSTEM
# ========================================================================= #
elif active_tab == "Alerts & Notifications":
    st.markdown(
        '<div class="pr-sec-header">'
        '<div class="pr-sec-code">System</div>'
        '<div class="pr-sec-heading">Smart Notification Center</div>'
        '<div class="pr-sec-desc">Centralized log of collar disconnections, battery warnings, behavioral shifts, and baseline status.</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    if _smart_alerts:
        for sev, title, msg in _smart_alerts:
            cls = "pr-alert-off" if sev == "danger" else ("pr-alert-warn" if sev == "warn" else "")
            st.markdown(f'<div class="pr-alert {cls}"><strong>{html.escape(title)}</strong><br>{html.escape(msg)}</div>', unsafe_allow_html=True)
    else:
        st.markdown(
            '<div class="pr-card">'
            '<div class="pr-kicker">All Clear</div>'
            '<div class="pr-sec-desc" style="margin-top:.25rem;">No device disconnections, battery warnings, or anomalous behavioral shifts detected.</div>'
            '</div>',
            unsafe_allow_html=True,
        )

elif active_tab == "NSQ 2027":
    st.markdown(
        '<div class="pr-nsq-hero">'
        '<div class="pr-nsq-eyebrow">National Science Quest 2027 · Baguio</div>'
        '<div class="pr-nsq-title">PURRCEPTION</div>'
        '<div class="pr-nsq-sub">ESP32-Based Edge-AI IMU and Sound Bio-Logging for Leopard Cat '
        '(<em>Prionailurus javanensis</em>) Release-Readiness</div>'
        '<div class="pr-nsq-school">Columban College, Inc. · Robotics and Intelligent Machines Category</div>'
        '</div>'
        '<div class="pr-kicker" style="margin:.4rem 0 .25rem;">Research Proponents</div>'
        '<div class="pr-team-grid">'
        '<div class="pr-team-card">'
        '<div class="pr-team-avatar"><img class="pr-team-photo" src="app/static/team/lemuel.png" alt="Lemuel Mora" style="transform:scale(1.12);object-position:center 18%;" /></div>'
        '<div class="pr-team-name">Lemuel Mora</div>'
        '<div class="pr-team-role">Researcher · Proponent</div>'
        '</div>'
        '<div class="pr-team-card">'
        '<div class="pr-team-avatar"><img class="pr-team-photo" src="app/static/team/jumarc.jpg" alt="Jumarc Aeron Raguine" style="transform:scale(1.24);object-position:center 20%;" /></div>'
        '<div class="pr-team-name">Jumarc Aeron Raguine</div>'
        '<div class="pr-team-role">Researcher · Proponent</div>'
        '</div>'
        '<div class="pr-team-card">'
        '<div class="pr-team-avatar"><img class="pr-team-photo" src="app/static/team/alliyah.png" alt="Alliyah Reighne Garcia" style="transform:scale(1.18);object-position:center 14%;" /></div>'
        '<div class="pr-team-name">Alliyah Reighne Garcia</div>'
        '<div class="pr-team-role">Researcher · Proponent</div>'
        '</div>'
        '</div>',
        unsafe_allow_html=True,
    )

elif active_tab == "Settings":
    st.markdown(
        '<div class="pr-sec-header">'
        '<div class="pr-sec-code">System</div>'
        '<div class="pr-sec-heading">Preferences &amp; Privacy</div>'
        '<div class="pr-sec-desc">Display preferences and data privacy guarantees.</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    cur_theme = "Dark Mode" if mw.is_dark() else "Light Mode"
    st.markdown(
        '<div class="pr-card">'
        '<div style="display:flex;align-items:center;justify-content:space-between;gap:.75rem;flex-wrap:wrap;">'
        '<div>'
        '<div style="font-size:.98rem;font-weight:800;color:var(--pr-ink-hi);">Global Theme</div>'
        '<div class="pr-sec-desc">Controlled from the single Appearance switcher in the sidebar and persisted across reloads.</div>'
        '</div>'
        f'<span class="pr-status pr-status-mut">{cur_theme}</span>'
        '</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    with st.expander("Data Privacy & Usage"):
        st.markdown(
            "Your collar's activity data belongs to you. It is stored in your own private Firebase "
            "space and scoped strictly to your account. Raw audio is processed on-device and never "
            "stored or transmitted during production monitoring.\n\n"
            "Behavioral assessments and Release-Readiness scores are observational research tools, "
            "not veterinary or medical diagnoses."
        )

elif active_tab == "Account":
    st.markdown(
        '<div class="pr-sec-header">'
        '<div class="pr-sec-code">System</div>'
        '<div class="pr-sec-heading">Account &amp; Session</div>'
        '<div class="pr-sec-desc">Manage your Purrception account, switch users, or sign out.</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="pr-card">'
        '<div class="pr-kicker">Signed in as</div>'
        f'<div style="font-size:1.05rem;font-weight:800;color:var(--pr-ink-hi);margin:.25rem 0 .95rem;">{_email_safe}</div>'
        '<div style="display:flex;gap:.65rem;flex-wrap:wrap;">'
        '<a href="app/static/account.html" target="_self" class="pr-link-btn-pri">Switch Account / Sign Up</a>'
        '<a href="app/static/account.html?logout=1" target="_self" class="pr-link-btn">Log Out</a>'
        '</div>'
        '</div>',
        unsafe_allow_html=True,
    )
