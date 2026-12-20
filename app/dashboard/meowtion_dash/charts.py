"""Branded chart helpers, so the dashboard's charts share one look without repeating the
Altair styling each time.
"""
import altair as alt
import pandas as pd

from .theme import is_dark

ACCENT = "#254B70"   # Steel blue


def _chart_ink():
    """Return (primary_label, muted_label, axis_line, offpeak_bar) for Light/Dark Purrception theme."""
    if is_dark():
        return "#F1F5F9", "#A7B4C5", "#34465A", "#33475E"
    return "#172B45", "#64748B", "#E2E5E8", "#D6D3C4"


PALETTE = [
    "#172B45",  # midnight navy
    "#E8B94F",  # marigold
    "#254B70",  # steel blue
    "#3B7A9E",  # slate blue
    "#C9972C",  # deep gold
    "#4B6B8A",  # muted denim
    "#8A9BAE",  # cool grey-blue
    "#D97706",  # warm amber
    "#1F4E5F",  # deep teal-navy
    "#6B7280",  # neutral slate
]

DARK_PALETTE = [
    "#6B9CC4",  # secondary blue (high contrast on #19283A)
    "#E8B94F",  # marigold
    "#38BDF8",  # sky blue
    "#F3D98B",  # soft yellow
    "#34D399",  # emerald
    "#93C5FD",  # light blue
    "#F59E0B",  # amber
    "#A78BFA",  # soft violet
    "#5EEAD4",  # teal
    "#94A3B8",  # slate
]


def _active_palette():
    return DARK_PALETTE if is_dark() else PALETTE


def readable_text(hex_colour):
    """Return black or white, whichever reads better on `hex_colour` (by sRGB relative luminance).
    Used so an activity button's label stays legible whatever palette colour sits behind it."""
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return "#000000" if lum > 0.6 else "#FFFFFF"


def activity_colors(activities):
    """Map each activity to a palette colour by its sorted position. Name-agnostic and stable, so
    a given activity gets the same colour regardless of which others are present. Returns
    {activity: hex}; share it between the filter buttons and the chart so they match."""
    ordered = sorted({str(a) for a in activities})
    pal = _active_palette()
    return {a: pal[i % len(pal)] for i, a in enumerate(ordered)}


def activity_scale(activities=None, colors=None):
    """An Altair colour scale for activities. Pass a precomputed `colors` map (so a chart matches the
    buttons exactly) or an iterable of `activities` to derive one."""
    cmap = colors if colors is not None else activity_colors(activities or [])
    return alt.Scale(domain=list(cmap), range=list(cmap.values()))


def event_timeline(data, colors=None, height=300, zoom_key=0):
    """Multi-day timeline drawn as rows of days: the y-axis is the calendar day and the x-axis is the
    time of day (spanning the data's actual range, shared across days). Each event is a horizontal bar from its start to
    its end time of day in its day's row, coloured by activity. `data` columns: `day`, `start`, `end`
    (time of day) and `activity` (see data.daily_segments). Pass `colors` to match the buttons.

    Scroll/drag zooms the time axis. `zoom_key` names the zoom selection: bump it (from a reset
    button) to change the spec, which remounts the chart at the full view , a scale-zoom can't
    otherwise be reset from Python."""
    scale = activity_scale(colors=colors) if colors else activity_scale(sorted(map(str, data["activity"].unique())))
    if len(data):
        # Span the x-axis to the time-of-day range actually present (rounded out to the hour), not a
        # fixed 00:00-24:00, so an incomplete day doesn't leave half the chart empty.
        lo = pd.Timestamp(data["start"].min()).floor("h")
        hi = pd.Timestamp(data["end"].max()).ceil("h")
        x_scale = alt.Scale(domain=[lo.isoformat(), hi.isoformat()], nice=False)
    else:
        x_scale = alt.Undefined
    ink, _muted, line, _off = _chart_ink()
    zoom = alt.selection_interval(bind="scales", encodings=["x"], name=f"zoom_{zoom_key}")
    return (
        alt.Chart(data)
        .mark_bar(cornerRadius=2)
        .encode(
            x=alt.X("start:T", title=None, scale=x_scale,
                    axis=alt.Axis(format="%H:%M", labelColor=ink, labelFontWeight=600, labelAngle=0)),
            x2="end:T",
            y=alt.Y("day:N", title=None, sort="ascending",
                    scale=alt.Scale(paddingInner=0.25),
                    axis=alt.Axis(labelColor=ink, labelFontWeight=600)),
            color=alt.Color("activity:N", scale=scale, legend=None),
            tooltip=["activity", "day",
                     alt.Tooltip("start:T", title="from", format="%H:%M"),
                     alt.Tooltip("end:T", title="to", format="%H:%M")],
        )
        .add_params(zoom)
        .properties(height=height, background="transparent")
        .configure_view(fill=None, stroke=None)
        .configure_axis(grid=False, domainColor=line, tickColor=line)
    )


def activity_totals(data, colors=None, height=240):
    """One bar per activity showing the TOTAL minutes spent on it across the selected period:
    x = activity, y = total minutes, bars coloured to match the filter buttons and sorted biggest
    first. `data` is event rows with `activity` and `event_duration` (minutes); pass `colors` to
    share the buttons' palette."""
    ink, muted, line, _off = _chart_ink()
    scale = activity_scale(colors=colors) if colors else activity_scale(sorted(map(str, data["activity"].unique())))
    return (
        alt.Chart(data)
        .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
        .encode(
            x=alt.X("activity:N", title=None, sort="-y",
                    axis=alt.Axis(labelAngle=0, labelColor=ink, labelFontWeight=600)),
            y=alt.Y("sum(event_duration):Q", title="total minutes",
                    axis=alt.Axis(labelColor=muted, titleColor=muted)),
            color=alt.Color("activity:N", scale=scale, legend=None),
            tooltip=[alt.Tooltip("activity:N", title="activity"),
                     alt.Tooltip("sum(event_duration):Q", title="minutes", format=".0f")],
        )
        .properties(height=height, background="transparent")
        .configure_view(fill=None, stroke=None)
        .configure_axis(grid=False, domainColor=line, tickColor=line)
    )


def crepuscular_profile(data, height=220):
    """Hourly active-minutes bar chart highlighting dawn (05-08) and dusk (17-20) crepuscular
    windows against off-peak hours. Expects the DataFrame from data.hourly_activity()."""
    ink, muted, line, offpeak = _chart_ink()
    dusk_col = "#6B9CC4" if is_dark() else "#254B70"
    win_scale = alt.Scale(
        domain=["Dawn (05-08)", "Dusk (17-20)", "Off-peak"],
        range=["#E8B94F", dusk_col, offpeak],
    )
    return (
        alt.Chart(data)
        .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
        .encode(
            x=alt.X("label:N", title="hour of day", sort=[f"{h:02d}:00" for h in range(24)],
                    axis=alt.Axis(labelAngle=-45, labelColor=ink, labelFontWeight=600)),
            y=alt.Y("minutes:Q", title="active minutes",
                    axis=alt.Axis(labelColor=muted, titleColor=muted)),
            color=alt.Color("window:N", scale=win_scale, title=None,
                            legend=alt.Legend(orient="top", direction="horizontal", labelColor=ink)),
            tooltip=[
                alt.Tooltip("label:N", title="hour"),
                alt.Tooltip("window:N", title="window"),
                alt.Tooltip("minutes:Q", title="active min", format=".1f"),
            ],
        )
        .properties(height=height, background="transparent")
        .configure_view(fill=None, stroke=None)
        .configure_axis(grid=False, domainColor=line, tickColor=line)
    )


def bar(data, x, y, y_title=None, temporal=False, time_format="%d %b"):
    """A branded Altair bar chart: lavender bars on a TRANSPARENT background, so it sits on the
    page's gradient instead of in a clashing white panel. `x`/`y` are column names.

    Pass temporal=True when `x` is a date/time column: bars stay in chronological order with dated
    axis labels. `time_format` controls those labels, e.g. "%d %b" for dates or "%H:%M" for hours.

    Examples:
        counts = df["activity"].value_counts().reset_index()
        counts.columns = ["activity", "count"]
        st.altair_chart(mw.bar(counts, "activity", "count", "events"), use_container_width=True)

        frame = mw.over_time(window, "Week")        # columns: when, event_duration
        st.altair_chart(mw.bar(frame, "when", "event_duration", "minutes", temporal=True),
                        use_container_width=True)
    """
    ink, muted, line, _off = _chart_ink()
    bar_col = "#6B9CC4" if is_dark() else ACCENT
    if temporal:
        x_enc = alt.X(f"{x}:T", title=None,
                      axis=alt.Axis(format=time_format, labelColor=ink, labelFontWeight=600))
        mark = dict(color=bar_col, cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
    else:
        x_enc = alt.X(f"{x}:N", title=None, sort="-y",
                      axis=alt.Axis(labelAngle=0, labelColor=ink, labelFontWeight=600))
        mark = dict(color=bar_col, cornerRadiusTopLeft=5, cornerRadiusTopRight=5, size=34)
    return (
        alt.Chart(data)
        .mark_bar(**mark)
        .encode(
            x=x_enc,
            y=alt.Y(f"{y}:Q", title=y_title, axis=alt.Axis(labelColor=muted, titleColor=muted)),
            tooltip=[x, y],
        )
        .properties(height=260, background="transparent")
        .configure_view(fill=None, stroke=None)
        .configure_axis(grid=False, domainColor=line, tickColor=line)
    )
