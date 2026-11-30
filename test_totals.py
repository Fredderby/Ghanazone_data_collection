"""Tests for the admin Totals tab (grand totals across all submissions, no breakdown)."""

import pytest

from app import app as flask_app

REQUESTED_FIELDS = (
    "total_locations",
    "total_pastors",
    "workers_brothers",
    "workers_sisters",
    "adults_m",
    "adults_f",
    "youths_m",
    "youths_f",
    "ypf_m",
    "ypf_f",
    "children_b",
    "children_g",
    "online_m",
    "online_f",
)


def full_row(country="Ghana", row_id=1, **overrides):
    """A complete submissions row mirroring the real schema, defaulting requested fields to 0."""
    row = {field: 0 for field in REQUESTED_FIELDS}
    # Campus exists in the real schema but is NOT a requested total; keep it nonzero to prove exclusion.
    row.update(campus_m=100, campus_f=100)
    row.update(country=country, id=row_id, submitted_at="2026-11-26 10:00:00")
    row.update(overrides)
    return row


@pytest.fixture
def client():
    flask_app.config["TESTING"] = True
    return flask_app.test_client()


def login(client):
    with client.session_transaction() as session:
        session["admin_authenticated"] = True


def test_totals_requires_login(client):
    response = client.get("/admin/totals")

    assert response.status_code == 302
    assert "/admin/login" in response.headers["Location"]


def test_totals_groups_sums_each_field_across_all_rows_without_breakdown():
    from app import _totals_groups

    row_one = full_row(
        country="Ghana",
        row_id=1,
        total_locations=1,
        total_pastors=2,
        workers_brothers=3,
        workers_sisters=4,
        adults_m=5,
        adults_f=6,
        youths_m=7,
        youths_f=8,
        ypf_m=9,
        ypf_f=10,
        children_b=11,
        children_g=12,
        online_m=13,
        online_f=14,
    )
    row_two = full_row(
        country="Sierra Leone",
        row_id=2,
        **{field: 1 for field in REQUESTED_FIELDS},
    )

    groups = _totals_groups([row_one, row_two])

    # Hand-derived literal expectation: row_one value + 1, no country/campus breakdown anywhere.
    assert groups == [
        {
            "title": "Organization",
            "metrics": [
                {"label": "Number of church Locations", "field": "total_locations", "value": 2},
                {"label": "Number of Pastors", "field": "total_pastors", "value": 3},
                {"label": "Church workers (Brothers)", "field": "workers_brothers", "value": 4},
                {"label": "Church workers (Sisters)", "field": "workers_sisters", "value": 5},
            ],
        },
        {
            "title": "Attendance",
            "metrics": [
                {"label": "Adults — Male", "field": "adults_m", "value": 6},
                {"label": "Adults — Female", "field": "adults_f", "value": 7},
                {"label": "Youths — Male", "field": "youths_m", "value": 8},
                {"label": "Youths — Female", "field": "youths_f", "value": 9},
                {"label": "YPF — Male", "field": "ypf_m", "value": 10},
                {"label": "YPF — Female", "field": "ypf_f", "value": 11},
                {"label": "Children — Male", "field": "children_b", "value": 12},
                {"label": "Children — Female", "field": "children_g", "value": 13},
            ],
        },
        {
            "title": "Online Attendees",
            "metrics": [
                {"label": "Online Attendees — Male", "field": "online_m", "value": 14},
                {"label": "Online Attendees — Female", "field": "online_f", "value": 15},
            ],
        },
    ]


def test_totals_groups_empty_when_no_submissions():
    from app import _totals_groups

    groups = _totals_groups([])

    flat = [m for g in groups for m in g["metrics"]]
    assert len(flat) == 14
    assert all(m["value"] == 0 for m in flat)
    # The app has no zone/region/division fields; nothing extra is emitted.
    assert all(set(m) == {"label", "field", "value"} for m in flat)


def test_totals_route_renders_kpi_cards_without_breakdown(client, monkeypatch):
    monkeypatch.setattr(
        "app.db.fetch_submissions",
        lambda: [full_row(country="Ghana", adults_m=5), full_row(country="Liberia", row_id=2, adults_m=7)],
    )
    login(client)

    response = client.get("/admin/totals")

    assert response.status_code == 200
    body = response.data.decode()
    assert "Totals" in body
    assert "Number of church Locations" in body
    assert "Number of Pastors" in body
    assert "Church workers (Brothers)" in body
    assert "Church workers (Sisters)" in body
    assert "Online Attendees" in body
    # No breakdown by country or by the unrequested Campus category.
    assert "Ghana" not in body
    assert "Liberia" not in body
    assert "Campus" not in body
    # Adults — Male totals summed across both rows (5 + 7 = 12).
    assert 'data-field="adults_m"' in body
    assert ">12<" in body


def test_totals_route_renders_zeros_when_no_submissions(client, monkeypatch):
    monkeypatch.setattr("app.db.fetch_submissions", lambda: [])
    login(client)

    response = client.get("/admin/totals")

    assert response.status_code == 200
    body = response.data.decode()
    assert body.count('class="kpi-card"') == 14
    assert body.count('kpi-value">0<') == 14
