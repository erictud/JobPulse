# import database repositories for scraping sources, users, jobs, and activity counts
from app.database.repositories import (
    ActivityRepository,
    JobRepository,
    SessionRepository,
    SourceRepository,
    UserRepository,
)
# import individual scraper factory from the scraping registry
from app.scraping.registry import get_scraper
# import aggregation, email alert, and statistics services from Section 3.1
from app.services.aggregation_service import AggregationService
from app.services.email_service import EmailAlertService
from app.services.statistics_service import StatisticsService


# administrative service controlling scraping sources, pipeline runs, and user accounts
class AdminService:
    def __init__(self, db_path=None):
        self.db_path = db_path
        self.sources = SourceRepository(db_path=db_path)
        self.users = UserRepository(db_path=db_path)
        self.sessions = SessionRepository(db_path=db_path)
        self.jobs = JobRepository(db_path=db_path)
        self.activity = ActivityRepository(db_path=db_path)
        self.aggregator = AggregationService(db_path=db_path)
        self.stats_service = StatisticsService()
        self.email_service = EmailAlertService()
        # make sure default scraping sources exist in SQLite
        self.sources.seed_default_sources()

    # list all configured scraping sources enriched with stored job counts per source
    def list_sources_with_stats(self):
        source_rows = self.sources.list_sources()
        all_jobs = self.jobs.list_all()
        counts_by_source = self.stats_service.get_source_counts(all_jobs)
        for src in source_rows:
            src["stored_jobs_count"] = counts_by_source.get(src["name"], 0)
        return source_rows

    # enable or disable a scraping source by id (or toggle when enabled is None)
    def set_source_enabled(self, source_id, enabled=None):
        existing = self.sources.get_by_id(source_id)
        if existing is None:
            raise ValueError(f"Scraping source {source_id} not found.")
        target_state = (not existing["is_enabled"]) if enabled is None else bool(enabled)
        return self.sources.set_enabled(source_id, target_state)

    # trigger scraping for one specific source or for all enabled sources
    def trigger_scraping(self, source_name=None, send_alerts=True, dry_run_emails=True):
        self.sources.seed_default_sources()
        if source_name is not None and str(source_name).strip() != "":
            src_cfg = self.sources.get_by_name(source_name)
            if src_cfg is None:
                raise ValueError(f"Unknown scraping source: {source_name}")
            selected_sources = [src_cfg]
        else:
            selected_sources = [s for s in self.sources.list_sources() if s["is_enabled"]]

        if len(selected_sources) == 0:
            return {
                "sources_run": [],
                "scraped_count": 0,
                "new_jobs_saved": 0,
                "total_jobs_in_db": self.jobs.count_jobs(),
                "alerts_sent": 0,
            }

        existing_keys = self.aggregator.get_existing_keys()
        collected_jobs = []
        run_names = []

        for src_cfg in selected_sources:
            name = src_cfg["name"]
            scraper = get_scraper(name)
            found_jobs = scraper.scrape(url=src_cfg["target_url"], existing_keys=existing_keys)
            for job in found_jobs:
                existing_keys.add(job.get_key())
                collected_jobs.append(job)
            self.sources.record_scrape_run(name, len(found_jobs))
            run_names.append(name)

        newly_saved = self.aggregator.save_jobs(collected_jobs)

        alerts_sent = 0
        if send_alerts and len(newly_saved) > 0:
            eligible_filters = self.activity.list_alert_eligible_filters()
            alerts_sent = self.email_service.process_alerts(
                newly_saved,
                eligible_filters,
                dry_run=dry_run_emails,
            )

        return {
            "sources_run": run_names,
            "scraped_count": len(collected_jobs),
            "new_jobs_saved": len(newly_saved),
            "total_jobs_in_db": self.jobs.count_jobs(),
            "alerts_sent": alerts_sent,
        }

    # return high-level metrics for the Admin Panel dashboard cards
    def get_system_overview(self):
        sources = self.list_sources_with_stats()
        enabled_count = sum(1 for s in sources if s["is_enabled"])
        return {
            "total_users": self.users.count_users(),
            "total_jobs": self.jobs.count_jobs(),
            "total_sources": len(sources),
            "enabled_sources": enabled_count,
            "total_saved_filters": self.activity.count_saved_filters(),
            "total_applications": self.activity.count_applications(),
        }

    # list all registered user accounts for admin review
    def list_users(self):
        return self.users.list_users()

    # change a user's role while protecting the currently logged-in admin from self-demotion
    def update_user_role(self, acting_admin_id, target_user_id, new_role):
        if int(acting_admin_id) == int(target_user_id) and new_role != "admin":
            raise ValueError("You cannot remove administrator privileges from your own account.")
        updated = self.users.set_role(target_user_id, new_role)
        if updated is None:
            raise ValueError("Target user not found.")
        return updated

    # toggle or set a user's active flag and revoke sessions when deactivating
    def toggle_user_active(self, acting_admin_id, target_user_id, is_active=None):
        if int(acting_admin_id) == int(target_user_id):
            raise ValueError("You cannot deactivate your own administrator account.")
        target = self.users.get_by_id(target_user_id)
        if target is None:
            raise ValueError("Target user not found.")
        next_state = (not target["is_active"]) if is_active is None else bool(is_active)
        updated = self.users.set_active_status(target_user_id, next_state)
        if not next_state:
            self.sessions.delete_user_sessions(target_user_id)
        return updated
