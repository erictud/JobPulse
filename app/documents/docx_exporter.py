# import datetime and os for timestamps and output folder creation
from datetime import datetime
import os

# import python-docx Document builder and font sizing utilities
from docx import Document
from docx.shared import Pt


# make sure the folder containing output_path exists
def _ensure_parent_dir(output_path):
    folder = os.path.dirname(os.path.abspath(output_path))
    if folder != "":
        os.makedirs(folder, exist_ok=True)


# convert a skills list or string into a readable comma-separated string
def _format_skills(skills):
    if isinstance(skills, list):
        return ", ".join(str(s) for s in skills if str(s).strip() != "")
    return str(skills or "")


# style header cells in a python-docx table row with bold text
def _populate_header_row(row, headers):
    for idx, text in enumerate(headers):
        cell = row.cells[idx]
        cell.text = ""
        run = cell.paragraphs[0].add_run(text)
        run.bold = True
        run.font.size = Pt(9.5)


# generate a downloadable DOCX summary report of job listings and market statistics
def export_jobs_to_docx(jobs, stats, output_path, filters_used=None):
    _ensure_parent_dir(output_path)
    doc = Document()

    doc.add_heading("JobPulse — IT Job Listings & Market Summary", level=0)

    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    filter_parts = []
    if filters_used:
        if filters_used.get("keywords"):
            filter_parts.append(f"Keywords: {filters_used['keywords']}")
        if filters_used.get("location"):
            filter_parts.append(f"Location: {filters_used['location']}")
        if filters_used.get("work_mode"):
            filter_parts.append(f"Work Mode: {filters_used['work_mode']}")
        if filters_used.get("source"):
            filter_parts.append(f"Source: {filters_used['source']}")
    criteria_str = " | ".join(filter_parts) if filter_parts else "All stored job listings"

    meta = doc.add_paragraph()
    meta.add_run(f"Generated at: {generated_at}\n").italic = True
    meta.add_run(f"Total Matching Jobs: {len(jobs)}\n")
    meta.add_run(f"Search Criteria: {criteria_str}")

    # Section 1: Market Statistics
    doc.add_heading("1. Market Statistics Overview", level=1)
    top_skills_str = ", ".join(f"{name} ({cnt})" for name, cnt in stats.get("top_skills", [])[:10]) or "None detected"
    work_modes_str = ", ".join(f"{mode}: {cnt}" for mode, cnt in stats.get("work_modes", {}).items()) or "N/A"
    sources_str = ", ".join(f"{src}: {cnt}" for src, cnt in stats.get("sources", {}).items()) or "N/A"

    doc.add_paragraph(f"Work Mode Breakdown: {work_modes_str}", style="List Bullet")
    doc.add_paragraph(f"Top Requested Skills: {top_skills_str}", style="List Bullet")
    doc.add_paragraph(f"Jobs per Source: {sources_str}", style="List Bullet")

    # Section 2: Job Listings Table
    doc.add_heading("2. Filtered Job Listings", level=1)
    if len(jobs) == 0:
        doc.add_paragraph("No job listings matched the selected criteria.")
    else:
        headers = ["#", "Title", "Company", "Location", "Work Mode", "Skills", "Source"]
        table = doc.add_table(rows=1, cols=len(headers))
        table.style = "Table Grid"
        _populate_header_row(table.rows[0], headers)

        for idx, job in enumerate(jobs, start=1):
            row_cells = table.add_row().cells
            values = [
                str(idx),
                str(job.get("title", "")),
                str(job.get("company", "")),
                str(job.get("location", "")),
                str(job.get("work_mode", "")),
                _format_skills(job.get("skills", [])) or "-",
                str(job.get("source", "")),
            ]
            for col_idx, val in enumerate(values):
                row_cells[col_idx].text = val

    doc.save(output_path)
    return os.path.abspath(output_path)


# generate a downloadable DOCX summary report of a user's personal applications
def export_applications_to_docx(user_email, applications, summary, output_path, user_name=""):
    _ensure_parent_dir(output_path)
    doc = Document()

    doc.add_heading("JobPulse — Personal Application Tracker Report", level=0)

    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    owner_label = f"{user_name} ({user_email})" if user_name else user_email

    meta = doc.add_paragraph()
    meta.add_run(f"Candidate: {owner_label}\n").bold = True
    meta.add_run(f"Generated at: {generated_at}\n").italic = True
    meta.add_run(f"Tracked Applications Included: {len(applications)}")

    # Section 1: Application Pipeline Summary Table
    doc.add_heading("1. Application Status Breakdown", level=1)
    status_headers = ["Total", "Saved", "Applied", "Interview", "Offer", "Rejected"]
    summary_table = doc.add_table(rows=2, cols=len(status_headers))
    summary_table.style = "Table Grid"
    _populate_header_row(summary_table.rows[0], status_headers)

    counts = [
        str(summary.get("total", len(applications))),
        str(summary.get("Saved", 0)),
        str(summary.get("Applied", 0)),
        str(summary.get("Interview", 0)),
        str(summary.get("Offer", 0)),
        str(summary.get("Rejected", 0)),
    ]
    for idx, val in enumerate(counts):
        summary_table.rows[1].cells[idx].text = val

    # Section 2: Detailed Applications Table
    doc.add_heading("2. Tracked Job Applications", level=1)
    if len(applications) == 0:
        doc.add_paragraph("No tracked job applications found for this user.")
    else:
        headers = ["#", "Job Title", "Company", "Location", "Work Mode", "Status", "Updated At", "Notes"]
        table = doc.add_table(rows=1, cols=len(headers))
        table.style = "Table Grid"
        _populate_header_row(table.rows[0], headers)

        for idx, app_rec in enumerate(applications, start=1):
            row_cells = table.add_row().cells
            values = [
                str(idx),
                str(app_rec.get("title", "")),
                str(app_rec.get("company", "")),
                str(app_rec.get("location", "")),
                str(app_rec.get("work_mode", "")),
                str(app_rec.get("status", "")),
                str(app_rec.get("updated_at", "")),
                str(app_rec.get("notes", "") or "-"),
            ]
            for col_idx, val in enumerate(values):
                row_cells[col_idx].text = val

    doc.save(output_path)
    return os.path.abspath(output_path)
