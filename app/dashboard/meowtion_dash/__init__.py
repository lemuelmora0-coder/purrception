"""meowtion_dash , the dashboard's plumbing, behind one clean import.

app.py and dashboard_view.py import everything they need from here, so they never touch
cookies, JWTs, or the raw Firebase JSON.

    import meowtion_dash as mw

Wiring (used by app.py):
    mw.configure_page()                      set page config (call FIRST)
    mw.brand_header()                        render the brand bar
    mw.require_session() -> (uid, token, is_demo)
    mw.live_view(uid, token)                 live current-state cards
    mw.fetch(uid, token) -> (status, data)   cached Firebase read
    mw.activity_dataframe(data, labels)      -> clean DataFrame
    mw.model_labels(data)                    -> list[str]

For charts (used by dashboard_view.py):
    mw.filter_by_activity(df, names)
    mw.filter_by_weekday(df, days)
    mw.filter_by_date_range(df, start, end)
    mw.last_n_days(df, n)
    mw.bar(frame, x, y, y_title)             branded Altair bar chart
    mw.EVENT_ICON, mw.fmt_time, mw.fmt_dur
"""
from .theme import (
    configure_page, brand_header, is_dark, render_theme_switcher,
    render_nav_header, render_sidebar_nav, inject_theme_css, NAV_ITEMS,
)
from .auth import require_session, session_email
from .firebase import fetch, rename_cat
from .data import (
    activity_dataframe, episode_records, model_labels, list_cats, iter_cats, EVENT_ICON, fmt_time, fmt_dur,
    canonical_activity,
    filter_by_activity, filter_by_weekday, filter_by_date_range, last_n_days,
    period_options, filter_to_window, over_time, daily_segments,
    trim_sparse_edge_days, health_signals,
    hourly_activity, release_readiness_index, rri_report_csv,
)
from .charts import bar, event_timeline, activity_colors, activity_totals, readable_text, crepuscular_profile
from .weather import weather_dataframe, window_weather, weather_caption
from .live import live_view, live_status_summary

__all__ = [
    "configure_page", "brand_header", "is_dark", "render_theme_switcher", "render_nav_header",
    "render_sidebar_nav", "inject_theme_css", "NAV_ITEMS",
    "require_session", "session_email", "fetch", "rename_cat", "live_view", "live_status_summary",
    "activity_dataframe", "episode_records", "model_labels", "list_cats", "iter_cats", "EVENT_ICON", "fmt_time", "fmt_dur",
    "canonical_activity",
    "filter_by_activity", "filter_by_weekday", "filter_by_date_range", "last_n_days",
    "period_options", "filter_to_window", "over_time", "daily_segments",
    "trim_sparse_edge_days", "health_signals",
    "hourly_activity", "release_readiness_index", "rri_report_csv",
    "bar", "event_timeline", "activity_colors", "activity_totals", "readable_text", "crepuscular_profile",
    "weather_dataframe", "window_weather", "weather_caption",
]
