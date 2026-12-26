# import datetime, os, and xml.sax.saxutils.escape for safe ReportLab Paragraph markup
from datetime import datetime
import os
from xml.sax.saxutils import escape

# import ReportLab Platypus layout components for clean multi-page PDF documents
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


# ensure the parent directory of an output file exists
def _ensure_parent_dir(output_path):
    folder = os.path.dirname(os.path.abspath(output_path))
    if folder != "":
        os.makedirs(folder, exist_ok=True)


# build custom ReportLab paragraph styles used across JobPulse PDF exports
def _build_pdf_styles():
    base = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "JobPulseTitle",
        parent=base["Title"],
        fontSize=18,
        leading=22,
        alignment=0,
        textColor=colors.HexColor("#1e293b"),
        spaceAfter=6,
    )
    subtitle_style = ParagraphStyle(
        "JobPulseSubtitle",
        parent=base["Normal"],
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#475569"),
        spaceAfter=14,
    )
    heading_style = ParagraphStyle(
        "JobPulseHeading",
        parent=base["Heading2"],
        fontSize=12.5,
        leading=16,
        textColor=colors.HexColor("#0f172a"),
        spaceBefore=10,
        spaceAfter=6,
    )
    cell_style = ParagraphStyle(
        "JobPulseCell",
        parent=base["Normal"],
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#1e293b"),
    )
    header_cell_style = ParagraphStyle(
        "JobPulseHeaderCell",
        parent=base["Normal"],
        fontSize=8.5,
        leading=11,
        textColor=colors.white,
    )
    return {
        "title": title_style,
        "subtitle": subtitle_style,
        "heading": heading_style,
        "cell": cell_style,
        "header_cell": header_cell_style,
    }


# format a skills list or string nicely for report cells
def _format_skills(skills):
    if isinstance(skills, list):
        return ", ".join(str(s) for s in skills if str(s).strip() != "")
    return str(skills or "")


# generate a downloadable PDF summary report of filtered job listings and market statistics
def export_jobs_to_pdf(jobs, stats, output_path, filters_used=None):
    _ensure_parent_dir(output_path)
    styles = _build_pdf_styles()
    doc = SimpleDocTemplate(
        output_path,
        pagesize=landscape(A4),
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
        title="JobPulse - IT Job Listings Summary Report",
    )

    elements = []
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    elements.append(Paragraph("JobPulse — IT Job Listings &amp; Market Summary", styles["title"]))

    filter_parts = []
    if filters_used:
        if filters_used.get("keywords"):
            filter_parts.append(f"Keywords: {escape(str(filters_used['keywords']))}")
        if filters_used.get("location"):
            filter_parts.append(f"Location: {escape(str(filters_used['location']))}")
        if filters_used.get("work_mode"):
            filter_parts.append(f"Work Mode: {escape(str(filters_used['work_mode']))}")
        if filters_used.get("source"):
            filter_parts.append(f"Source: {escape(str(filters_used['source']))}")
    filter_summary = " | ".join(filter_parts) if filter_parts else "All stored job listings"
    elements.append(
        Paragraph(
            f"Generated at: {generated_at} &nbsp;&bull;&nbsp; Total Jobs: {len(jobs)} &nbsp;&bull;&nbsp; Criteria: {filter_summary}",
            styles["subtitle"],
        )
    )

    # Section 1: Market Overview Table
    elements.append(Paragraph("1. Market Statistics Overview", styles["heading"]))
    top_skills_str = ", ".join(f"{name} ({cnt})" for name, cnt in stats.get("top_skills", [])[:8]) or "None detected"
    work_modes_str = ", ".join(f"{mode}: {cnt}" for mode, cnt in stats.get("work_modes", {}).items()) or "N/A"
    sources_str = ", ".join(f"{src}: {cnt}" for src, cnt in stats.get("sources", {}).items()) or "N/A"

    summary_rows = [
        [
            Paragraph("<b>Metric</b>", styles["header_cell"]),
            Paragraph("<b>Summary</b>", styles["header_cell"]),
        ],
        [
            Paragraph("Total Matching Jobs", styles["cell"]),
            Paragraph(escape(str(stats.get("total_jobs", len(jobs)))), styles["cell"]),
        ],
        [
            Paragraph("Work Mode Distribution", styles["cell"]),
            Paragraph(escape(work_modes_str), styles["cell"]),
        ],
        [
            Paragraph("Top Requested Technologies", styles["cell"]),
            Paragraph(escape(top_skills_str), styles["cell"]),
        ],
        [
            Paragraph("Jobs by Source", styles["cell"]),
            Paragraph(escape(sources_str), styles["cell"]),
        ],
    ]
    summary_table = Table(summary_rows, colWidths=[6.0 * cm, 20.5 * cm])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1d4ed8")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(summary_table)
    elements.append(Spacer(1, 0.5 * cm))

    # Section 2: Job Listings Table
    elements.append(Paragraph("2. Job Listings", styles["heading"]))
    if len(jobs) == 0:
        elements.append(Paragraph("No job listings matched the selected criteria.", styles["cell"]))
    else:
        job_rows = [
            [
                Paragraph("<b>#</b>", styles["header_cell"]),
                Paragraph("<b>Title</b>", styles["header_cell"]),
                Paragraph("<b>Company</b>", styles["header_cell"]),
                Paragraph("<b>Location</b>", styles["header_cell"]),
                Paragraph("<b>Mode</b>", styles["header_cell"]),
                Paragraph("<b>Required Skills</b>", styles["header_cell"]),
                Paragraph("<b>Source</b>", styles["header_cell"]),
            ]
        ]
        for idx, job in enumerate(jobs, start=1):
            skills_txt = _format_skills(job.get("skills", [])) or "-"
            job_rows.append(
                [
                    Paragraph(str(idx), styles["cell"]),
                    Paragraph(escape(str(job.get("title", ""))), styles["cell"]),
                    Paragraph(escape(str(job.get("company", ""))), styles["cell"]),
                    Paragraph(escape(str(job.get("location", ""))), styles["cell"]),
                    Paragraph(escape(str(job.get("work_mode", ""))), styles["cell"]),
                    Paragraph(escape(skills_txt), styles["cell"]),
                    Paragraph(escape(str(job.get("source", ""))), styles["cell"]),
                ]
            )

        jobs_table = Table(
            job_rows,
            colWidths=[1.1 * cm, 6.4 * cm, 4.0 * cm, 3.8 * cm, 2.3 * cm, 6.3 * cm, 2.6 * cm],
            repeatRows=1,
        )
        jobs_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(jobs_table)

    doc.build(elements)
    return os.path.abspath(output_path)


# generate a downloadable PDF summary report of a user's personal job applications
def export_applications_to_pdf(user_email, applications, summary, output_path, user_name=""):
    _ensure_parent_dir(output_path)
    styles = _build_pdf_styles()
    doc = SimpleDocTemplate(
        output_path,
        pagesize=landscape(A4),
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
        title="JobPulse - Personal Applications Report",
    )

    elements = []
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    owner_label = f"{escape(user_name)} ({escape(user_email)})" if user_name else escape(user_email)

    elements.append(Paragraph("JobPulse — Personal Application Tracker Report", styles["title"]))
    elements.append(
        Paragraph(
            f"Candidate: {owner_label} &nbsp;&bull;&nbsp; Generated at: {generated_at} &nbsp;&bull;&nbsp; Tracked Records: {len(applications)}",
            styles["subtitle"],
        )
    )

    # Section 1: Application Status Pipeline Summary
    elements.append(Paragraph("1. Application Status Breakdown", styles["heading"]))
    status_headers = ["Total", "Saved", "Applied", "Interview", "Offer", "Rejected"]
    summary_rows = [
        [Paragraph(f"<b>{h}</b>", styles["header_cell"]) for h in status_headers],
        [
            Paragraph(str(summary.get("total", len(applications))), styles["cell"]),
            Paragraph(str(summary.get("Saved", 0)), styles["cell"]),
            Paragraph(str(summary.get("Applied", 0)), styles["cell"]),
            Paragraph(str(summary.get("Interview", 0)), styles["cell"]),
            Paragraph(str(summary.get("Offer", 0)), styles["cell"]),
            Paragraph(str(summary.get("Rejected", 0)), styles["cell"]),
        ],
    ]
    pipeline_table = Table(summary_rows, colWidths=[4.4 * cm] * 6)
    pipeline_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1d4ed8")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#f8fafc")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(pipeline_table)
    elements.append(Spacer(1, 0.5 * cm))

    # Section 2: Detailed Application Records
    elements.append(Paragraph("2. Tracked Job Applications", styles["heading"]))
    if len(applications) == 0:
        elements.append(Paragraph("No tracked applications found for this account.", styles["cell"]))
    else:
        app_rows = [
            [
                Paragraph("<b>#</b>", styles["header_cell"]),
                Paragraph("<b>Job Title</b>", styles["header_cell"]),
                Paragraph("<b>Company</b>", styles["header_cell"]),
                Paragraph("<b>Location / Mode</b>", styles["header_cell"]),
                Paragraph("<b>Status</b>", styles["header_cell"]),
                Paragraph("<b>Last Updated</b>", styles["header_cell"]),
                Paragraph("<b>Notes</b>", styles["header_cell"]),
            ]
        ]
        for idx, app_rec in enumerate(applications, start=1):
            loc_mode = f"{app_rec.get('location', '')} ({app_rec.get('work_mode', '')})"
            notes_txt = str(app_rec.get("notes", "") or "-")
            app_rows.append(
                [
                    Paragraph(str(idx), styles["cell"]),
                    Paragraph(escape(str(app_rec.get("title", ""))), styles["cell"]),
                    Paragraph(escape(str(app_rec.get("company", ""))), styles["cell"]),
                    Paragraph(escape(loc_mode), styles["cell"]),
                    Paragraph(f"<b>{escape(str(app_rec.get('status', '')))}</b>", styles["cell"]),
                    Paragraph(escape(str(app_rec.get("updated_at", ""))), styles["cell"]),
                    Paragraph(escape(notes_txt), styles["cell"]),
                ]
            )

        apps_table = Table(
            app_rows,
            colWidths=[1.1 * cm, 5.8 * cm, 4.0 * cm, 4.5 * cm, 2.5 * cm, 3.3 * cm, 5.3 * cm],
            repeatRows=1,
        )
        apps_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(apps_table)

    doc.build(elements)
    return os.path.abspath(output_path)
