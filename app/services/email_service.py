# import EmailMessage to build clean utf-8 emails
from email.message import EmailMessage
# import os so we can read SMTP credentials from environment variables
import os
# import smtplib from python standard library to send emails over SMTP
import smtplib


# simple helper to load key=value pairs from a local .env file
def load_env_file(env_path=".env"):
    # if the .env file does not exist, just do nothing
    if not os.path.exists(env_path):
        return
    # open and read each line of the .env file
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            # remove spaces and newline characters
            line = line.strip()
            # skip empty lines and comment lines starting with #
            if line == "" or line.startswith("#"):
                continue
            # split only on the first "=" sign
            if "=" in line:
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                # only set the variable if it is not already set in the environment
                if key not in os.environ:
                    os.environ[key] = value


# helper function to read a field from either a ScrapedJob object or a dictionary
def _get_field(job, field_name, default=""):
    # handle dictionary jobs
    if isinstance(job, dict):
        return job.get(field_name, default)
    # handle ScrapedJob objects
    return getattr(job, field_name, default)


# check if one job matches a user's saved filter criteria
def job_matches_filter(job, saved_filter):
    # read the job fields in lowercase for case-insensitive matching
    title = str(_get_field(job, "title", "")).lower()
    company = str(_get_field(job, "company", "")).lower()
    location = str(_get_field(job, "location", "")).lower()
    work_mode = str(_get_field(job, "work_mode", "")).lower()

    # convert the job's skills into one lowercase string
    skills = _get_field(job, "skills", [])
    if isinstance(skills, list):
        skills_text = " ".join(skills).lower()
    else:
        skills_text = str(skills).lower()

    # read the filter criteria (empty string means "any")
    keyword = str(saved_filter.get("keyword", "")).strip().lower()
    filter_location = str(saved_filter.get("location", "")).strip().lower()
    filter_mode = str(saved_filter.get("work_mode", "")).strip().lower()

    # if keyword is set, check if it appears in title, skills, or company
    if keyword != "":
        searchable = title + " " + skills_text + " " + company
        if keyword not in searchable:
            return False

    # if location filter is set, check if it appears in the job location
    if filter_location != "":
        if filter_location not in location:
            return False

    # if work mode filter is set, check if it matches the job work mode
    if filter_mode != "":
        if filter_mode != work_mode:
            return False

    # all criteria passed, so this job is a match
    return True


# service class responsible for matching jobs to saved filters and sending SMTP emails
class EmailAlertService:
    # constructor loads SMTP configuration from .env and environment variables
    def __init__(self, env_path=".env"):
        # load .env file if it exists
        load_env_file(env_path)
        # read SMTP server settings from environment variables
        self.smtp_host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
        self.smtp_port = int(os.environ.get("SMTP_PORT", "587"))
        self.smtp_user = os.environ.get("SMTP_USER", "")
        self.smtp_password = os.environ.get("SMTP_PASSWORD", "")
        self.smtp_from = os.environ.get("SMTP_FROM", self.smtp_user)

    # build the plain-text body of an alert email for a list of matched jobs
    def build_email_body(self, matching_jobs):
        # start with a simple greeting header
        lines = [
            "Hello,",
            "",
            f"JobPulse found {len(matching_jobs)} new IT job(s) matching your saved filters:",
            "",
        ]
        # add one short block for each matching job
        for index, job in enumerate(matching_jobs, start=1):
            # read job details
            title = _get_field(job, "title", "Unknown Title")
            company = _get_field(job, "company", "Unknown Company")
            location = _get_field(job, "location", "Unspecified")
            work_mode = _get_field(job, "work_mode", "Unknown")
            url = _get_field(job, "url", "")
            skills = _get_field(job, "skills", [])
            # format skills nicely as comma-separated text
            skills_text = ", ".join(skills) if isinstance(skills, list) else str(skills)

            # append formatted lines for this job
            lines.append(f"{index}. {title} at {company}")
            lines.append(f"   Location: {location} ({work_mode})")
            if skills_text != "":
                lines.append(f"   Skills: {skills_text}")
            lines.append(f"   Link: {url}")
            lines.append("")

        # add a short sign-off at the end
        lines.append("Good luck with your applications!")
        lines.append("- JobPulse")
        # join all lines with newline characters
        return "\n".join(lines)

    # send one email using smtplib (or just print it when dry_run=True)
    def send_email(self, to_email, subject, body, dry_run=False):
        # if dry_run is enabled, print the email instead of connecting to an SMTP server
        if dry_run:
            print("=" * 50)
            print(f"[DRY RUN EMAIL] To: {to_email}")
            print(f"Subject: {subject}")
            print("-" * 50)
            print(body)
            print("=" * 50)
            return True

        # make sure SMTP credentials are configured before trying to connect
        if self.smtp_user == "" or self.smtp_password == "":
            print("[email] SMTP_USER or SMTP_PASSWORD is missing in .env; skipping email send.")
            return False

        # create the email message object
        msg = EmailMessage()
        # set sender, recipient, subject, and body
        msg["From"] = self.smtp_from
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.set_content(body)

        # try to connect to the SMTP server and send the email
        try:
            # connect to SMTP server with a 15 second timeout
            with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=15) as server:
                # upgrade the connection to encrypted TLS
                server.starttls()
                # log in with the configured username and password
                server.login(self.smtp_user, self.smtp_password)
                # send the message
                server.send_message(msg)
            # print confirmation
            print(f"[email] sent alert email to {to_email}")
            return True
        except Exception as e:
            # print the error so scraping does not crash if email fails
            print(f"[email] failed to send email to {to_email}: {e}")
            return False

    # match newly scraped jobs against all saved filters and send one email per user
    def process_alerts(self, new_jobs, saved_filters, dry_run=False):
        # group matching jobs by user email so we do not spam the same user with multiple emails
        matches_by_email = {}

        # check every saved filter against every newly scraped job
        for saved_filter in saved_filters:
            # get the user's email address
            user_email = str(saved_filter.get("user_email", "")).strip()
            if user_email == "":
                continue

            # check each new job against this filter
            for job in new_jobs:
                if job_matches_filter(job, saved_filter):
                    # create the list for this user if it does not exist yet
                    if user_email not in matches_by_email:
                        matches_by_email[user_email] = []

                    # avoid adding the same job twice if two filters of the same user matched it
                    job_url = _get_field(job, "url", "")
                    already_added = False
                    for existing in matches_by_email[user_email]:
                        if _get_field(existing, "url", "") == job_url:
                            already_added = True
                            break
                    if not already_added:
                        matches_by_email[user_email].append(job)

        # counter for how many emails were sent successfully
        sent_count = 0
        # send one combined alert email to each user who had matches
        for user_email, matched_jobs in matches_by_email.items():
            # build the subject line and message body
            subject = f"JobPulse Alert: {len(matched_jobs)} new matching IT job(s)"
            body = self.build_email_body(matched_jobs)
            # send the email (or print it in dry_run mode)
            ok = self.send_email(user_email, subject, body, dry_run=dry_run)
            if ok:
                sent_count = sent_count + 1

        # return how many alert emails were sent
        return sent_count
