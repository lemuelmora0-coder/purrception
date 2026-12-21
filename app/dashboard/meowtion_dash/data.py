"""Turn the raw Firebase JSON into a clean, chart-ready pandas DataFrame, plus small
helpers for formatting and filtering. The dashboard view uses these; it never has to
understand the Firebase structure itself.
"""
import datetime
import io
import math

import pandas as pd

# Emoji per activity, for the live cards and any labelled chart. Unknown -> a neutral dot.
EVENT_ICON = {"resting": "🛋", "moving": "🐾", "eating": "🍽", "drinking": "💧",
              "purring": "💜", "grooming": "🧼",
              "sleep": "😴", "rest": "🛋", "active": "🐾", "walk": "🚶", "play": "🧶",
              "groom": "🧼", "drink": "💧", "eat": "🍽", "purr": "💜"}

# Canonical display names, so real-collar model labels (Eat, Drink, Groom, ...) read exactly like the
# simulated ones (Eating, Drinking, Grooming, ...). Keyed by the lowercased raw label; anything not
# listed just gets capitalised, so new/unknown labels still display sensibly.
ACTIVITY_DISPLAY = {
    "eat": "Eating", "eating": "Eating",
    "drink": "Drinking", "drinking": "Drinking",
    "groom": "Grooming", "grooming": "Grooming",
    "purr": "Purring", "purring": "Purring",
    "rest": "Resting", "resting": "Resting",
    "sleep": "Sleeping", "sleeping": "Sleeping",
    "move": "Moving", "moving": "Moving",
    "walk": "Walking", "walking": "Walking",
    "play": "Playing", "playing": "Playing",
}


def canonical_activity(name):
    """Map a raw activity label to its display name, so a real collar's labels (Eat, Drink) read the
    same as the simulated ones (Eating, Drinking). Unknown labels are just capitalised."""
    s = str(name).strip()
    return ACTIVITY_DISPLAY.get(s.lower(), s.capitalize())


PHT = datetime.timezone(datetime.timedelta(hours=8))  # Philippine Standard Time (UTC+8)


def fmt_time(ms):
    """Epoch milliseconds -> 'dd Mon · HH:MM' (Philippine Standard Time)."""
    return datetime.datetime.fromtimestamp(ms / 1000, tz=PHT).strftime("%d %b · %H:%M")


def fmt_dur(s):
    """Seconds -> '2m 05s' (or '45s' under a minute)."""
    return f"{s // 60}m {s % 60:02d}s" if s >= 60 else f"{s}s"


def model_labels(data):
    """The trained model's class names. The collar reports a class INDEX in its telemetry;
    we map index -> name here, so the collar stays label-agnostic."""
    return (data or {}).get("models", {}).get("labels") or []


def iter_cats(data):
    """Yield one record per cat/collar, whether it's nested under a station or STANDALONE (a
    simulated collar needs no station , its data sits directly on the device). Each record:
        {id, name, events, current, simulated, weather, via, path}
    `path` is the cat node under users/<uid>/ (used by fetch_live to read just the live bits)."""
    devices = (data or {}).get("devices", {})
    for dev_id, dev in devices.items():
        if not isinstance(dev, dict):
            continue
        if dev.get("type") == "station":
            wx = (dev.get("weather") or {}).get("current")
            for cat_id, cat in (dev.get("cats") or {}).items():
                if not isinstance(cat, dict):
                    continue
                reg = devices.get(cat_id) or {}
                yield {"id": cat_id,
                       "name": reg.get("name") or cat.get("name") or cat_id,
                       "events": cat.get("events") or {},
                       "current": cat.get("current") or {},
                       "simulated": bool(reg.get("simulated") or cat.get("simulated")),
                       "weather": wx, "via": dev.get("name", "station"),
                       "path": f"devices/{dev_id}/cats/{cat_id}"}
        elif dev.get("events") or dev.get("current"):     # standalone collar holding its own data
            yield {"id": dev_id,
                   "name": dev.get("name") or dev_id,
                   "events": dev.get("events") or {},
                   "current": dev.get("current") or {},
                   "simulated": bool(dev.get("simulated")),
                   "weather": (dev.get("weather") or {}).get("current"), "via": None,
                   "path": f"devices/{dev_id}"}


def list_cats(data):
    """Every cat/collar on the account as [(name, cat_id), ...]. For the collar switcher."""
    out, seen = [], set()
    for rec in iter_cats(data):
        if rec["id"] not in seen:
            seen.add(rec["id"])
            out.append((rec["name"], rec["id"]))
    return out


def episode_records(data, labels, only_cat=None):
    """Return a list of detailed episode dicts for the History Explorer (with start/end times,
    classification confidence, and recording source) without altering activity_dataframe()'s schema."""
    out = []
    for rec in iter_cats(data):
        if only_cat and rec["name"] != only_cat:
            continue
        via = f"via {rec['via']}" if rec.get("via") else ""
        is_sim = bool(rec.get("simulated"))
        for ev in rec["events"].values():
            start_ms = ev.get("start")
            if not isinstance(start_ms, (int, float)):
                continue
            dur_sec = max(0, int(round(ev.get("durationSec") or 0)))
            start_dt = datetime.datetime.fromtimestamp(start_ms / 1000, tz=PHT)
            end_dt = start_dt + datetime.timedelta(seconds=dur_sec)
            ecls = ev.get("cls")
            ver = ev.get("ver")
            if (ver == 2 and ecls == 0xFD) or str(ev.get("type", "")).lower() == "charging":
                continue
            if ver == 2 and ecls == 0xFE:
                activity = "Resting"
                conf_str = "Low-power gate"
                source = f"Activity Gate{' · ' + via if via else ''}"
            elif ver == 2 and isinstance(ecls, int) and 0 <= ecls < len(labels):
                activity = canonical_activity(labels[ecls])
                cval = ev.get("conf")
                conf_str = f"{int(cval)}%" if isinstance(cval, (int, float)) else "On-device model"
                source = f"On-Device AI{' · ' + via if via else ''}"
            else:
                activity = canonical_activity(ev.get("type", "unknown"))
                conf_str = "Simulated" if is_sim else "Legacy telemetry"
                source = "Simulated proxy" if is_sim else (f"Collar{' · ' + via if via else ''}")
            out.append({
                "cat": rec["name"],
                "activity": activity,
                "event_date": start_dt.strftime("%Y-%m-%d"),
                "start_ms": start_ms,
                "start_str": start_dt.strftime("%I:%M %p").lstrip("0"),
                "end_str": end_dt.strftime("%I:%M %p").lstrip("0"),
                "duration_sec": dur_sec,
                "duration_str": fmt_dur(dur_sec),
                "confidence": conf_str,
                "source": source,
            })
    out.sort(key=lambda r: r["start_ms"], reverse=True)
    return out


def activity_dataframe(data, labels):
    """Flatten every cat's logged events into one DataFrame, one row per event.

    Columns (chosen to match the beginner Streamlit tutorial, so tutorial chart code just works):

        cat | activity | event_date | event_weekday_name | start_time | event_duration

    `event_duration` is in minutes. `activity` is the trained model's label for real
    (ver == 2) events, otherwise the stored state name.
    """
    rows = []
    for rec in iter_cats(data):
        for ev in rec["events"].values():
            start = ev.get("start")
            if not isinstance(start, (int, float)):
                continue
            when = datetime.datetime.fromtimestamp(start / 1000, tz=PHT)
            ecls = ev.get("cls")
            if (ev.get("ver") == 2 and ecls == 0xFD) or str(ev.get("type", "")).lower() == "charging":
                continue
            if ev.get("ver") == 2 and isinstance(ecls, int) and 0 <= ecls < len(labels):
                activity = labels[ecls]                # real on-device class -> action name
            else:
                activity = ev.get("type", "unknown")   # older / simulated event
            rows.append({
                "cat": rec["name"],
                "activity": canonical_activity(activity),
                "event_date": when.strftime("%Y-%m-%d"),
                "event_weekday_name": when.strftime("%A"),
                "start_time": when.strftime("%H:%M"),
                "event_duration": round((ev.get("durationSec") or 0) / 60.0, 2),  # minutes
            })
    return pd.DataFrame(rows, columns=["cat", "activity", "event_date",
                                       "event_weekday_name", "start_time", "event_duration"])


# ---------------------------------------------------------------------------
# Filter helpers for the dashboard. Each takes the DataFrame and returns a new,
# filtered DataFrame, so they chain: filter_by_weekday(filter_by_activity(df, "Eat"), "Monday").
# ---------------------------------------------------------------------------
def filter_by_activity(df, activities):
    """Keep rows whose activity is `activities` (a single name or a list of names)."""
    if isinstance(activities, str):
        activities = [activities]
    return df[df["activity"].isin(activities)]


def filter_by_weekday(df, weekdays):
    """Keep rows on the given weekday name(s), e.g. 'Saturday' or ['Saturday', 'Sunday']."""
    if isinstance(weekdays, str):
        weekdays = [weekdays]
    return df[df["event_weekday_name"].isin(weekdays)]


def filter_by_date_range(df, start=None, end=None):
    """Keep rows with event_date (YYYY-MM-DD) between `start` and `end`, inclusive.
    Either bound may be None. Dates are ISO strings, so a plain string compare is correct."""
    out = df
    if start:
        out = out[out["event_date"] >= str(start)]
    if end:
        out = out[out["event_date"] <= str(end)]
    return out


def last_n_days(df, n=7):
    """Keep rows from the most recent `n` calendar days present in the data."""
    if df.empty:
        return df
    latest = datetime.date.fromisoformat(df["event_date"].max())
    cutoff = (latest - datetime.timedelta(days=n - 1)).isoformat()
    return df[df["event_date"] >= cutoff]


# ---------------------------------------------------------------------------
# Drill-down by time window. The dashboard lets the viewer pick a span (one Day,
# Week, or Month) and which specific window, then charts just that window.
# ---------------------------------------------------------------------------
def period_options(df, period):
    """The distinct Day / Week / Month windows present in df, newest first.

    Returns a list of (label, key) pairs; `key` is what filter_to_window() expects.
    """
    if df.empty:
        return []
    dates = pd.to_datetime(df["event_date"])
    if period == "Week":
        starts = sorted(set(dates.dt.to_period("W").dt.start_time), reverse=True)
        return [(f"Week of {d.strftime('%d %b %Y')}", d.strftime("%Y-%m-%d")) for d in starts]
    if period == "Month":
        months = sorted(set(dates.dt.to_period("M").astype(str)), reverse=True)   # "YYYY-MM"
        return [(pd.Period(m).strftime("%B %Y"), m) for m in months]
    days = sorted(set(df["event_date"]), reverse=True)                            # "YYYY-MM-DD"
    return [(pd.to_datetime(d).strftime("%a %d %b %Y"), d) for d in days]


def filter_to_window(df, period, key):
    """Keep only the rows inside the chosen window (the `key` from period_options)."""
    if df.empty or not key:
        return df.iloc[0:0]
    if period == "Week":
        start = pd.to_datetime(key)
        dates = pd.to_datetime(df["event_date"])
        return df[(dates >= start) & (dates < start + pd.Timedelta(days=7))]
    if period == "Month":
        return df[df["event_date"].str.startswith(key)]   # key is "YYYY-MM"
    return df[df["event_date"] == key]                    # key is one day


def over_time(df, period, value="event_duration"):
    """Sum `value` along the x-axis of the chosen window, SPLIT BY ACTIVITY: per HOUR within a Day,
    per DATE within a Week or Month. Returns columns `when` (datetime), `activity`, and `value`,
    ready for a stacked bar chart coloured by activity."""
    if df.empty:
        return pd.DataFrame(columns=["when", "activity", value])
    if period == "Day":
        when = pd.to_datetime(df["event_date"] + " " + df["start_time"]).dt.floor("h")  # the hour
    else:
        when = pd.to_datetime(df["event_date"]).dt.normalize()                          # the date
    return df.assign(when=when).groupby(["when", "activity"])[value].sum().reset_index()


_TOD_REF = pd.Timestamp("2000-01-01")   # shared reference date for the "time of day" axis


def daily_segments(df):
    """Split each event by calendar day for a rows-of-days timeline: the `day` is the y value, and
    the event's time-of-day span is mapped onto a shared reference date so every day plots on one
    00:00-24:00 x-axis. An event crossing midnight yields one row per day. Columns: `day`
    (YYYY-MM-DD), `start`, `end` (time of day, on the reference date), `activity`."""
    cols = ["day", "start", "end", "activity"]
    rows = []
    for _, e in df.iterrows():
        start = pd.to_datetime(f"{e['event_date']} {e['start_time']}")
        end = start + pd.Timedelta(minutes=float(e["event_duration"]))
        if end <= start:                       # zero/negative duration: nothing to draw
            continue
        day0 = start.normalize()               # midnight of the event's (current) day
        while day0 < end:
            nxt = day0 + pd.Timedelta(days=1)
            seg_start, seg_end = max(start, day0), min(end, nxt)
            rows.append({"day": day0.strftime("%Y-%m-%d"),
                         "start": _TOD_REF + (seg_start - day0),   # time of day on the reference date
                         "end": _TOD_REF + (seg_end - day0),
                         "activity": e["activity"]})
            day0 = nxt
    if not rows:
        return pd.DataFrame(columns=cols)
    return pd.DataFrame(rows, columns=cols)


def trim_sparse_edge_days(frame, min_fraction=0.1):
    """Drop near-empty leading/trailing days from a daily_segments frame, keeping everything between
    them (interior days are never dropped, so no gaps appear). A boundary day is trimmed when its
    total activity is below `min_fraction` of the busiest day's, which removes the incomplete edge
    days a date range often clips into. Returns the frame restricted to the kept day span."""
    if frame.empty:
        return frame
    mins = (frame["end"] - frame["start"]).dt.total_seconds().groupby(frame["day"]).sum()
    if len(mins) <= 1:
        return frame
    keep = mins[mins >= min_fraction * mins.max()].index   # the busiest day always qualifies
    lo, hi = keep.min(), keep.max()
    return frame[(frame["day"] >= lo) & (frame["day"] <= hi)]


# Health-relevant habits, most informative first. Appetite and thirst changes are classic early
# warnings, and how much a cat grooms is one of the clearest behavioural health signals (grooming
# less can mean pain/illness; a lot more can mean stress or skin trouble), so those three lead, then
# rest (lethargy) and movement. Both the simulated labels (Eating/Drinking/Grooming/Purring) and any
# real-collar model labels (Eat/Drink/...) are listed so whichever a collar uses gets prioritised.
_HEALTH_PRIORITY = ["Eating", "Eat", "Drinking", "Drink", "Grooming", "Resting",
                    "Moving", "Purring", "Active", "Walk", "Sleep", "Play"]


def health_signals(df, recent_days=3, baseline_days=14, limit=4):
    """Compare each watched habit's RECENT daily average to a longer BASELINE, to surface routine
    changes worth noticing.

    Returns a list (most informative first) of dicts:
        {activity, recent, baseline, change_pct}   minutes/day; change_pct is None if no baseline.
    """
    if df.empty:
        return []
    present = set(df["activity"])
    watch = [a for a in _HEALTH_PRIORITY if a in present][:limit]
    daily = df.groupby(["event_date", "activity"])["event_duration"].sum().reset_index()
    all_days = sorted(df["event_date"].unique())   # days with any data; missing activity = 0 mins
    # Events are logged when an action ENDS, so the latest day is usually still in progress and
    # under-counts (e.g. a long overnight rest hasn't been written yet). Drop it so "recent vs usual"
    # compares whole days only, instead of reading a partial day as a sudden drop.
    if len(all_days) > recent_days + 1:
        all_days = all_days[:-1]
    out = []
    for act in watch:
        sub = daily[daily["activity"] == act]
        by_date = dict(zip(sub["event_date"], sub["event_duration"]))
        series = [by_date.get(d, 0.0) for d in all_days]
        recent = series[-recent_days:]
        base = series[max(0, len(series) - recent_days - baseline_days):len(series) - recent_days]
        r = sum(recent) / len(recent) if recent else 0.0
        b = (sum(base) / len(base)) if base else None
        change = ((r - b) / b * 100) if b else None
        out.append({"activity": act, "recent": r, "baseline": b, "change_pct": change})
    return out


# ---------------------------------------------------------------------------
# Purrception Release-Readiness Index (RRI) — Proof-of-Concept Framework.
# Validated on domestic cat proxies; weights/thresholds are designed to be
# recalibrated with wildlife veterinarians before wild leopard cat deployment.
# ---------------------------------------------------------------------------
_REST_ACTIVITIES = {"Resting", "Rest", "Sleeping", "Sleep"}
_DAWN_HOURS = {5, 6, 7}       # 05:00 - 07:59
_DUSK_HOURS = {17, 18, 19}    # 17:00 - 19:59


def hourly_activity(df):
    """Aggregate active (non-resting/non-sleeping) minutes by hour of day (0..23) and tag each
    hour with its circadian window ('Dawn (05-08)', 'Dusk (17-20)', or 'Off-peak')."""
    rows = []
    totals = {h: 0.0 for h in range(24)}
    if not df.empty:
        active = df[~df["activity"].isin(_REST_ACTIVITIES)]
        for _, row in active.iterrows():
            st_str = str(row.get("start_time", ""))
            try:
                hour = int(st_str.split(":")[0]) % 24
            except (ValueError, IndexError):
                continue
            totals[hour] += max(0.0, float(row.get("event_duration", 0.0)))
    for h in range(24):
        if h in _DAWN_HOURS:
            window = "Dawn (05-08)"
        elif h in _DUSK_HOURS:
            window = "Dusk (17-20)"
        else:
            window = "Off-peak"
        rows.append({"hour": h, "label": f"{h:02d}:00", "minutes": round(totals[h], 2), "window": window})
    return pd.DataFrame(rows, columns=["hour", "label", "minutes", "window"])


def release_readiness_index(df, recent_days=3, baseline_days=14):
    """Compute the Purrception Release-Readiness Index (RRI, 0-100) from logged behavior events.

    Three interpretable sub-scores:
      1. crepuscular_score (35%): share of active time occurring in dawn (05-08) & dusk (17-20)
         windows, scaled so >=50% crepuscular activity achieves 100.
      2. diversity_score (30%): normalised Shannon diversity index across observed behaviors,
         rewarding a balanced natural repertoire over monotonous resting or pacing.
      3. stability_score (35%): rolling z-score stability of watched habits against the cat's own
         baseline (None until enough baseline days exist; weights re-normalise automatically).

    Returns a dict:
        {score, tier, crepuscular_score, crepuscular_pct, diversity_score,
         stability_score, flags, n_days, proxy_note}
    """
    proxy_note = (
        "Proof-of-concept scoring framework validated on domestic cat proxies; "
        "thresholds should be recalibrated with wildlife veterinarians prior to wild release."
    )
    if df.empty:
        return {
            "score": 0.0, "tier": "Insufficient Data",
            "crepuscular_score": 0.0, "crepuscular_pct": 0.0,
            "diversity_score": 0.0, "stability_score": None,
            "flags": ["No logged behavior events yet."],
            "n_days": 0, "proxy_note": proxy_note,
        }

    n_days = int(df["event_date"].nunique())
    flags = []

    # 1. Crepuscular alignment (dawn + dusk share of active minutes)
    hdf = hourly_activity(df)
    total_active = float(hdf["minutes"].sum())
    crep_active = float(hdf[hdf["window"] != "Off-peak"]["minutes"].sum())
    crep_ratio = (crep_active / total_active) if total_active > 0 else 0.0
    crepuscular_score = round(min(100.0, (crep_ratio / 0.50) * 100.0), 1)
    if total_active > 0 and crep_ratio < 0.25:
        flags.append(f"Low crepuscular alignment ({crep_ratio * 100:.0f}% of active time at dawn/dusk).")

    # 2. Behavioral diversity (normalised Shannon entropy over observed activities)
    by_act = df.groupby("activity")["event_duration"].sum()
    by_act = by_act[by_act > 0]
    total_dur = float(by_act.sum())
    if len(by_act) >= 2 and total_dur > 0:
        probs = [float(v) / total_dur for v in by_act.values]
        entropy = -sum(p * math.log(p) for p in probs if p > 0)
        diversity_score = round(min(100.0, (entropy / math.log(len(by_act))) * 100.0), 1)
    else:
        diversity_score = 0.0
        flags.append("Narrow behavioral repertoire (fewer than 2 distinct behaviors logged).")

    # 3. Routine stability (rolling z-score across watched habits vs. baseline)
    daily = df.groupby(["event_date", "activity"])["event_duration"].sum().reset_index()
    all_days = sorted(df["event_date"].unique())
    if len(all_days) > recent_days + 1:
        all_days = all_days[:-1]   # drop partial latest day, matching health_signals()
    present = set(df["activity"])
    watch = [a for a in _HEALTH_PRIORITY if a in present][:4]

    habit_scores = []
    for act in watch:
        sub = daily[daily["activity"] == act]
        by_date = dict(zip(sub["event_date"], sub["event_duration"]))
        series = [by_date.get(d, 0.0) for d in all_days]
        recent = series[-recent_days:]
        base = series[max(0, len(series) - recent_days - baseline_days):len(series) - recent_days]
        if len(base) < 2 or not recent:
            continue
        mu = sum(base) / len(base)
        var = sum((x - mu) ** 2 for x in base) / len(base)
        sd = max(math.sqrt(var), 0.15 * mu, 1.0)
        r_mean = sum(recent) / len(recent)
        z = abs(r_mean - mu) / sd
        # z <= 1.0 -> 100 (normal variation); z >= 3.0 -> 0 (strong anomaly)
        h_score = max(0.0, min(100.0, 100.0 * (1.0 - max(0.0, z - 1.0) / 2.0)))
        habit_scores.append(h_score)
        if z >= 2.0:
            direction = "above" if r_mean > mu else "below"
            flags.append(f"{act} is {z:.1f} SD {direction} baseline ({r_mean:.1f} vs {mu:.1f} min/day).")

    stability_score = round(sum(habit_scores) / len(habit_scores), 1) if habit_scores else None

    # Weighted composite score
    if stability_score is not None:
        score = round(0.35 * crepuscular_score + 0.30 * diversity_score + 0.35 * stability_score, 1)
    else:
        score = round((0.35 * crepuscular_score + 0.30 * diversity_score) / 0.65, 1)

    if score >= 75.0:
        tier = "High Proxy Readiness"
    elif score >= 50.0:
        tier = "Moderate — Continue Monitoring"
    else:
        tier = "Low — Behavioral Review Recommended"

    return {
        "score": score,
        "tier": tier,
        "crepuscular_score": crepuscular_score,
        "crepuscular_pct": round(crep_ratio * 100.0, 1),
        "diversity_score": diversity_score,
        "stability_score": stability_score,
        "flags": flags,
        "n_days": n_days,
        "proxy_note": proxy_note,
    }


def rri_report_csv(df, rri, signals=None):
    """Build a clean CSV assessment report for veterinary / wildlife rehabilitation review."""
    buf = io.StringIO()
    buf.write("Section,Metric,Value,Notes\n")
    buf.write(f"Release-Readiness Index,Composite Score,{rri['score']}/100,{rri['tier']}\n")
    buf.write(f"Release-Readiness Index,Crepuscular Alignment,{rri['crepuscular_score']}/100,{rri['crepuscular_pct']}% of active time at dawn/dusk\n")
    buf.write(f"Release-Readiness Index,Behavioral Diversity,{rri['diversity_score']}/100,Normalised Shannon entropy\n")
    stab = f"{rri['stability_score']}/100" if rri["stability_score"] is not None else "Building baseline"
    buf.write(f"Release-Readiness Index,Routine Stability,{stab},Rolling z-score vs baseline\n")
    buf.write(f"Release-Readiness Index,Days Monitored,{rri['n_days']},{rri['proxy_note']}\n")
    for flag in rri.get("flags") or []:
        safe = str(flag).replace('"', "'")
        buf.write(f"Alert,Flag,\"{safe}\",\n")
    for s in signals or []:
        chg = f"{s['change_pct']:+.1f}%" if s.get("change_pct") is not None else "n/a"
        base = f"{s['baseline']:.1f}" if s.get("baseline") is not None else "n/a"
        buf.write(f"Habit Signal,{s['activity']},{s['recent']:.1f} min/day,baseline {base} ({chg})\n")
    if not df.empty:
        totals = df.groupby("activity")["event_duration"].sum().sort_values(ascending=False)
        for act, mins in totals.items():
            buf.write(f"Total Duration,{act},{mins:.1f} min,Across all logged days\n")
    return buf.getvalue()
