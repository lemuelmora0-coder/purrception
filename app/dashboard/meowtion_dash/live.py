"""Overview Command-Center Telemetry: Hero Classification Card + Compact Recent Activity List.

Strictly distinguishes LIVE classification from LAST RECORDED (offline) classification so
historical data from an offline collar never appears live.
"""
import datetime
import html
import time

import streamlit as st

from .firebase import fetch, fetch_live
from .data import fmt_dur, model_labels, iter_cats, canonical_activity


def _fmt_ago(ts_ms, now_ms):
    if not isinstance(ts_ms, (int, float)) or ts_ms <= 0:
        return None
    sec = max(0, int((now_ms - ts_ms) / 1000))
    if sec < 60:
        return f"{sec}s ago"
    if sec < 3600:
        return f"{sec // 60}m ago"
    if sec < 86400:
        return f"{sec // 3600}h ago"
    return f"{sec // 86400}d ago"


PHT = datetime.timezone(datetime.timedelta(hours=8))  # Philippine Standard Time (UTC+8)


def _fmt_sync_time(ts_ms, online):
    if not isinstance(ts_ms, (int, float)) or ts_ms <= 0:
        return "—"
    dt = datetime.datetime.fromtimestamp(ts_ms / 1000, tz=PHT)
    clock = dt.strftime("%I:%M %p").lstrip("0")
    return clock if online else f"{dt.strftime('%b %d')} · {clock}"


def _weather_parts(weather):
    """Return (temp_str, cond_str) for the inline telemetry strip."""
    if not weather:
        return "—", "—"
    temp = weather.get("tempC")
    temp_str = f"{temp}°C" if temp is not None else "—"
    cond = str(weather.get("condition") or "").strip()
    raining = bool(weather.get("raining"))
    if raining and (not cond or "rain" in cond.lower()):
        cond_str = "Rain"
    elif raining:
        cond_str = f"{cond} · Rain"
    else:
        cond_str = cond.title() if cond else "Clear"
    return temp_str, cond_str


def live_status_summary(data, only_cat=None):
    """Unified (status_label, is_online) for the top bar & device status views."""
    cats = list(iter_cats(data))
    if not cats:
        return "Dashboard Ready", True
    shown = [r for r in cats if not only_cat or r["name"] == only_cat] or cats
    rec = shown[0]
    cur = rec.get("current") or {}
    now_ms = time.time() * 1000
    ts = cur.get("ts")
    is_sim = bool(rec.get("simulated"))
    fresh = isinstance(ts, (int, float)) and (now_ms - ts) < 35000
    if is_sim or fresh:
        if (cur.get("ver") == 2 and cur.get("cls") == 0xFD) or str(cur.get("state", "")).lower() == "charging":
            return "Charging · Logging Paused", True
        return "Connected · Live", True
    ago = _fmt_ago(ts, now_ms)
    return (f"Offline · {ago}", False) if ago else ("Offline", False)


def _dot_color(activity_name):
    low = str(activity_name).lower()
    if any(k in low for k in ("groom", "eat", "drink", "feed")):
        return "#E9B947"
    if any(k in low for k in ("walk", "mov", "play", "run")):
        return "#34D399"
    return "#6B9CC4"


def live_view(uid, token, only_cat=None, part="all", every=10):
    """Render Command-Center Hero Card (part='current') or Recent Activity Card (part='recent')."""

    @st.fragment(run_every=every)
    def _show():
        status, data = fetch(uid, token)
        if status == 401:
            st.error("Session expired — please sign in again.")
            return

        labels = model_labels(data)
        cats = list(iter_cats(data))
        if not cats:
            st.info("No cat profiles registered yet. Open Devices & Pairing to connect a collar.")
            return
        shown = [r for r in cats if not only_cat or r["name"] == only_cat]

        live = fetch_live(uid, token, tuple((r["id"], r["path"]) for r in shown))
        now_ms = time.time() * 1000

        for rec in shown:
            lv = live.get(rec["id"]) or {}
            cur = lv.get("current") or rec["current"] or {}
            events = lv.get("events") or rec["events"] or {}

            cat_name = rec["name"]
            is_sim = rec["simulated"]
            ts = cur.get("ts")
            fresh = isinstance(ts, (int, float)) and (now_ms - ts) < 35000
            real = cur.get("ver") == 2
            detected = None
            if real:
                cls = cur.get("cls")
                if isinstance(cls, int) and 0 <= cls < len(labels):
                    detected = canonical_activity(labels[cls])

            if part in ("all", "current"):
                online = is_sim or fresh
                ago = _fmt_ago(ts, now_ms)
                conn_label = "Connected · Live" if online else (f"Offline · {ago}" if ago else "Offline")
                conn_cls = "pr-status-ok" if online else "pr-status-off"
                dot_cls = "pr-dot-live" if online else "pr-dot-off"

                batt = cur.get("battery")
                batt_str = f"{batt}%" if isinstance(batt, (int, float)) else "—"
                temp_str, cond_str = _weather_parts(rec["weather"])
                sync_str = _fmt_sync_time(ts, online)

                sub_txt = (
                    "Currently detected behavior (live)"
                    if online
                    else "Last recorded classification · Collar offline"
                )

                is_charging = online and (
                    (real and cur.get("cls") == 0xFD) or str(cur.get("state", "")).lower() == "charging"
                )
                if is_charging:
                    conn_label = "Charging · Paused"
                    conn_cls = "pr-status-warn"
                    sub_txt = "USB power detected · Activity logging automatically paused"
                    behav = "Charging"
                    conf_label = "Battery level (excluded from behavioral baseline)"
                    conf_pct = max(0, min(100, int(batt))) if isinstance(batt, (int, float)) else 0
                    conf_text = f"{conf_pct}%" if isinstance(batt, (int, float)) else "Charging"
                elif real and cur.get("cls") == 0xFE:
                    behav = "Resting"
                    conf_label = "Low-power activity gate" if online else "Last recorded confidence (low-power gate)"
                    conf_pct = 100
                    conf_text = "Gate active" if online else "Historical"
                elif real:
                    behav = detected if detected else "Classifying..."
                    conf_val = cur.get("conf")
                    conf_label = "Classification confidence" if online else "Last recorded confidence"
                    conf_pct = max(0, min(100, int(conf_val))) if isinstance(conf_val, (int, float)) else 0
                    conf_text = f"{conf_pct}%" if isinstance(conf_val, (int, float)) else "—"
                else:
                    behav = canonical_activity(cur.get("state", "Standby")) if cur.get("state") else "Standby"
                    conf_label = "Telemetry status"
                    conf_pct = 100 if online else 0
                    conf_text = "Simulated" if is_sim else ("Awaiting model" if online else "Offline")

                bar_cls = "pr-bar-fill" if online else "pr-bar-fill pr-bar-fill-off"
                via_txt = (
                    f"Domestic proxy subject · Edge-AI IMU & Sound via {rec['via']}"
                    if rec.get("via")
                    else ("Simulated Leopard Cat proxy" if is_sim else "Domestic proxy subject · Edge-AI IMU & Sound")
                )

                st.markdown(
                    '<div class="pr-hero-panel">'
                    '<div class="pr-monitor-head">'
                    '<div>'
                    f'<div class="pr-monitor-name">{html.escape(cat_name)}</div>'
                    f'<div class="pr-monitor-sub">{html.escape(via_txt)}</div>'
                    '</div>'
                    f'<span class="pr-status {conn_cls}"><span class="{dot_cls}"></span>{html.escape(conn_label)}</span>'
                    '</div>'
                    f'<div class="pr-monitor-behav">{html.escape(behav)}</div>'
                    f'<div class="pr-monitor-sub">{html.escape(sub_txt)}</div>'
                    '<div class="pr-conf-row">'
                    f'<span>{html.escape(conf_label)}</span>'
                    f'<span class="pr-conf-pct">{html.escape(conf_text)}</span>'
                    '</div>'
                    f'<div class="pr-bar-track"><div class="{bar_cls}" style="width:{conf_pct}%;"></div></div>'
                    '<div class="pr-telem-strip">'
                    f'<div><div class="pr-telem-val">{html.escape(batt_str)}</div><div class="pr-telem-lbl">Battery</div></div>'
                    f'<div><div class="pr-telem-val">{html.escape(temp_str)}</div><div class="pr-telem-lbl">Temperature</div></div>'
                    f'<div><div class="pr-telem-val">{html.escape(cond_str)}</div><div class="pr-telem-lbl">Weather</div></div>'
                    f'<div><div class="pr-telem-val">{html.escape(sync_str)}</div><div class="pr-telem-lbl">Last sync</div></div>'
                    '</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )

            if part in ("all", "recent"):
                recent = sorted(events.values(), key=lambda e: e.get("start", 0), reverse=True)
                if not recent:
                    st.markdown(
                        '<div class="pr-recent-panel">'
                        '<div class="pr-kicker">Recent activity</div>'
                        '<div class="pr-monitor-sub" style="margin-top:.55rem;">No completed episodes logged yet.</div>'
                        '</div>',
                        unsafe_allow_html=True,
                    )
                else:
                    rows = []
                    for e in recent[:6]:
                        ecls = e.get("cls")
                        if e.get("ver") == 2 and isinstance(ecls, int) and 0 <= ecls < len(labels):
                            name = canonical_activity(labels[ecls])
                        else:
                            name = canonical_activity(e.get("type", "Unknown"))
                        dt = datetime.datetime.fromtimestamp(e.get("start", 0) / 1000, tz=PHT)
                        t_str = dt.strftime("%I:%M %p").lstrip("0")
                        dur_str = fmt_dur(e.get("durationSec", 0))
                        dot_col = _dot_color(name)
                        rows.append(
                            '<div class="pr-rec-row">'
                            '<div class="pr-rec-left">'
                            f'<span class="pr-rec-dot" style="background:{dot_col};"></span>'
                            f'<span class="pr-rec-name">{html.escape(name)}</span>'
                            f'<span class="pr-rec-dur">{html.escape(dur_str)}</span>'
                            '</div>'
                            f'<span class="pr-rec-time">{html.escape(t_str)}</span>'
                            '</div>'
                        )
                    st.markdown(
                        '<div class="pr-recent-panel">'
                        '<div class="pr-kicker" style="margin-bottom:.35rem;">Recent activity</div>'
                        f'{"".join(rows)}'
                        '</div>',
                        unsafe_allow_html=True,
                    )

    _show()
