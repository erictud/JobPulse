import os


def test_public_dashboard_search_stats_and_job_report_downloads(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "Backend Python Developer" in resp.text
    assert "Remote DevOps Engineer" in resp.text

    filtered = client.get("/jobs", params={"keywords": "fastapi", "work_mode": "Hybrid"})
    assert filtered.status_code == 200
    assert "AlphaTech" in filtered.text
    assert "CloudNine" not in filtered.text

    stats_resp = client.get("/statistics")
    assert stats_resp.status_code == 200
    assert "Top Requested Technologies" in stats_resp.text

    pdf_resp = client.get("/reports/jobs", params={"fmt": "pdf", "keywords": "docker"})
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"].startswith("application/pdf")
    assert pdf_resp.content[:4] == b"%PDF"

    docx_resp = client.get("/reports/jobs", params={"fmt": "docx"})
    assert docx_resp.status_code == 200
    assert "wordprocessingml" in docx_resp.headers["content-type"]


def test_user_auth_application_tracker_crud_and_personal_exports(client):
    unauth = client.get("/applications", follow_redirects=False)
    assert unauth.status_code == 303
    assert "/login" in unauth.headers["location"]

    reg = client.post(
        "/register",
        data={
            "full_name": "Elena Ionescu",
            "email": "elena@example.com",
            "password": "SecretPass123",
            "confirm_password": "SecretPass123",
            "email_alerts_enabled": "on",
        },
        follow_redirects=True,
    )
    assert reg.status_code == 200
    assert "Elena Ionescu" in reg.text

    forbidden = client.get("/admin")
    assert forbidden.status_code == 403
    assert "Access Denied" in forbidden.text

    # External next_url values must fall back to local '/' instead of redirecting off-site.
    save_resp = client.post(
        "/jobs/1/save",
        data={"next_url": "https://evil.example/phish"},
        follow_redirects=False,
    )
    assert save_resp.status_code == 303
    assert save_resp.headers["location"].startswith("/?")

    track_resp = client.post(
        "/applications/track",
        data={"job_id": 1, "mode": "apply", "notes": "Applied on company portal"},
        follow_redirects=True,
    )
    assert track_resp.status_code == 200
    assert "Applied" in track_resp.text

    upd_resp = client.post(
        "/applications/1/update",
        data={"status": "Interview", "notes": "Scheduled technical call"},
        follow_redirects=True,
    )
    assert upd_resp.status_code == 200
    assert "Interview" in upd_resp.text
    assert "Scheduled technical call" in upd_resp.text

    flt_resp = client.post(
        "/filters/create",
        data={"keyword": "Python", "location": "Europe", "work_mode": "Remote", "next_url": "/account"},
        follow_redirects=True,
    )
    assert flt_resp.status_code == 200
    assert "Python" in flt_resp.text

    app_pdf = client.get("/reports/applications", params={"fmt": "pdf"})
    assert app_pdf.status_code == 200
    assert app_pdf.content[:4] == b"%PDF"

    app_docx = client.get("/reports/applications", params={"fmt": "docx"})
    assert app_docx.status_code == 200
    assert len(app_docx.content) > 500

    del_resp = client.post("/applications/1/delete", follow_redirects=True)
    assert del_resp.status_code == 200

    out_resp = client.post("/logout", follow_redirects=False)
    assert out_resp.status_code == 303


def test_admin_login_and_source_management_endpoints(client):
    admin_email = os.environ.get("ADMIN_EMAIL", "admin@jobpulse.local")
    admin_password = os.environ.get("ADMIN_PASSWORD", "Admin123!")

    login_resp = client.post(
        "/login",
        data={"email": admin_email, "password": admin_password},
        follow_redirects=True,
    )
    assert login_resp.status_code == 200

    panel = client.get("/admin")
    assert panel.status_code == 200
    assert "Administrator Control Panel" in panel.text
    assert "Python.org Jobs" in panel.text

    toggle = client.post("/admin/sources/1/toggle", follow_redirects=True)
    assert toggle.status_code == 200
    assert "disabled" in toggle.text.lower() or "enabled" in toggle.text.lower()
