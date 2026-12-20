"""Unit tests for the Purrception Release-Readiness Index (RRI) proof-of-concept framework,
including synthetic stress-anomaly validation (testing anomaly detection without stressing real cats).

Run:  python -m pytest app/dashboard/tests
"""
import datetime
import importlib.util
import pathlib

import pandas as pd

# Load data.py directly so we don't trigger the package __init__ (which imports Streamlit).
_DATA_PATH = pathlib.Path(__file__).resolve().parents[1] / "meowtion_dash" / "data.py"
_spec = importlib.util.spec_from_file_location("mw_data", _DATA_PATH)
mw = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mw)


def _make_day(date_str, eating=20.0, drinking=6.0, grooming=15.0, moving=30.0, resting=300.0,
              active_hour="06:00", dusk_hour="18:00"):
    return [
        {"cat": "Mochi", "activity": "Eating", "event_date": date_str,
         "event_weekday_name": "Monday", "start_time": active_hour, "event_duration": eating},
        {"cat": "Mochi", "activity": "Drinking", "event_date": date_str,
         "event_weekday_name": "Monday", "start_time": active_hour, "event_duration": drinking},
        {"cat": "Mochi", "activity": "Grooming", "event_date": date_str,
         "event_weekday_name": "Monday", "start_time": dusk_hour, "event_duration": grooming},
        {"cat": "Mochi", "activity": "Moving", "event_date": date_str,
         "event_weekday_name": "Monday", "start_time": dusk_hour, "event_duration": moving},
        {"cat": "Mochi", "activity": "Resting", "event_date": date_str,
         "event_weekday_name": "Monday", "start_time": "12:00", "event_duration": resting},
    ]


def test_hourly_activity_buckets_dawn_dusk_offpeak():
    rows = _make_day("2026-03-01", eating=10.0, drinking=5.0, grooming=15.0, moving=20.0, resting=200.0)
    df = pd.DataFrame(rows)
    hdf = mw.hourly_activity(df)
    assert len(hdf) == 24
    # Resting at 12:00 must be excluded from active minutes
    assert float(hdf.loc[hdf["hour"] == 12, "minutes"].iloc[0]) == 0.0
    assert float(hdf.loc[hdf["hour"] == 6, "minutes"].iloc[0]) == 15.0
    assert float(hdf.loc[hdf["hour"] == 18, "minutes"].iloc[0]) == 35.0
    assert hdf.loc[hdf["hour"] == 6, "window"].iloc[0] == "Dawn (05-08)"
    assert hdf.loc[hdf["hour"] == 18, "window"].iloc[0] == "Dusk (17-20)"


def test_rri_high_for_crepuscular_balanced_stable_proxy():
    start = datetime.date(2026, 3, 1)
    rows = []
    for i in range(10):
        d = (start + datetime.timedelta(days=i)).isoformat()
        rows.extend(_make_day(d))
    df = pd.DataFrame(rows)
    rri = mw.release_readiness_index(df)
    assert rri["crepuscular_score"] == 100.0
    assert rri["stability_score"] == 100.0
    assert rri["score"] >= 75.0
    assert rri["tier"] == "High Proxy Readiness"
    assert rri["flags"] == []


def test_rri_flags_synthetic_stress_drop_in_eating():
    """Synthetic validation: 7 normal baseline days followed by 3 days of sharp appetite drop
    plus a partial latest day. Validates z-score anomaly detection without stressing real animals."""
    start = datetime.date(2026, 3, 1)
    rows = []
    for i in range(7):
        d = (start + datetime.timedelta(days=i)).isoformat()
        rows.extend(_make_day(d, eating=25.0))
    for i in range(7, 11):
        d = (start + datetime.timedelta(days=i)).isoformat()
        rows.extend(_make_day(d, eating=3.0))
    df = pd.DataFrame(rows)
    rri = mw.release_readiness_index(df)
    assert rri["stability_score"] is not None
    assert rri["stability_score"] < 80.0
    assert any("Eating" in f and "below baseline" in f for f in rri["flags"])


def test_rri_report_csv_contains_key_sections():
    df = pd.DataFrame(_make_day("2026-03-01"))
    rri = mw.release_readiness_index(df)
    csv_text = mw.rri_report_csv(df, rri, signals=mw.health_signals(df))
    assert "Composite Score" in csv_text
    assert "Crepuscular Alignment" in csv_text
    assert "Behavioral Diversity" in csv_text
    assert "Total Duration,Eating" in csv_text
