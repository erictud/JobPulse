# import argparse for simple command line options
import argparse

# import our section 3.1 services
from app.services.aggregation_service import AggregationService
from app.services.email_service import EmailAlertService
from app.services.statistics_service import StatisticsService


# helper to print market statistics nicely in the terminal
def print_stats(stats):
    # print total jobs count
    print("\n=== Market Statistics ===")
    print("Total jobs:", stats["total_jobs"])

    # print top requested skills
    print("\nTop Skills:")
    for skill, count in stats["top_skills"]:
        print(f"  - {skill}: {count}")

    # print work mode breakdown
    print("\nWork Modes:")
    for mode, count in stats["work_modes"].items():
        print(f"  - {mode}: {count}")

    # print jobs per source website
    print("\nSources:")
    for source, count in stats["sources"].items():
        print(f"  - {source}: {count}")

    # print top hiring companies
    print("\nTop Companies:")
    for company, count in stats["top_companies"]:
        print(f"  - {company}: {count}")


# main entry point for running: python3 -m app.services ...
def main():
    # create command line argument parser
    parser = argparse.ArgumentParser(description="Run JobPulse aggregation, stats, and email alerts.")
    # option to run the full scrape -> save to db -> send alerts pipeline
    parser.add_argument("--run", action="store_true", help="Scrape jobs, save to DB, and run alerts")
    # option to pick specific sources when using --run
    parser.add_argument("--sources", nargs="+", default=None, help="Which sites to scrape")
    # option to print stats from the local sqlite database
    parser.add_argument("--stats", action="store_true", help="Print market stats from the database")
    # option to print stats directly from a csv file
    parser.add_argument("--stats-csv", default=None, help="Print market stats from a CSV file")
    # option to preview email alerts on a csv file without sending real emails
    parser.add_argument("--test-alerts-csv", default=None, help="Test email alert matching on a CSV file")
    # option to add a saved alert filter to the database
    parser.add_argument("--add-filter", default=None, help="User email to save an alert filter for")
    # filter criteria used with --add-filter
    parser.add_argument("--keyword", default="", help="Keyword for saved filter")
    parser.add_argument("--location", default="", help="Location for saved filter")
    parser.add_argument("--work-mode", default="", help="Work mode for saved filter (Remote/Hybrid/On-site)")
    # dry run flag so you can preview emails in the terminal instead of sending via SMTP
    parser.add_argument("--dry-run", action="store_true", help="Print alert emails instead of sending")
    # optional path to sqlite database file
    parser.add_argument("--db", default=None, help="Path to sqlite database file (default: jobpulse.db)")

    # parse command line arguments
    args = parser.parse_args()

    # create instances of our services
    aggregator = AggregationService(db_path=args.db)
    stats_service = StatisticsService()
    email_service = EmailAlertService()

    # handle adding a new saved alert filter
    if args.add_filter is not None:
        aggregator.add_saved_filter(
            user_email=args.add_filter,
            keyword=args.keyword,
            location=args.location,
            work_mode=args.work_mode,
        )
        print(f"Saved alert filter for {args.add_filter}")

    # handle running the full scrape -> database -> email alerts pipeline
    if args.run:
        summary = aggregator.run_scraping_pipeline(
            sources=args.sources,
            email_service=email_service,
            dry_run_emails=args.dry_run,
        )
        print("Pipeline summary:", summary)

    # handle showing market statistics from a csv file
    if args.stats_csv is not None:
        jobs = aggregator.load_jobs_from_csv(args.stats_csv)
        stats = stats_service.calculate_all_stats(jobs)
        print_stats(stats)

    # handle testing email alert matching using jobs from a csv file
    if args.test_alerts_csv is not None:
        jobs = aggregator.load_jobs_from_csv(args.test_alerts_csv)
        saved_filters = aggregator.load_saved_filters()
        sent = email_service.process_alerts(jobs, saved_filters, dry_run=True)
        print(f"Matched and previewed {sent} alert email(s).")

    # handle showing market statistics from the local sqlite database
    if args.stats:
        jobs = aggregator.load_all_jobs()
        stats = stats_service.calculate_all_stats(jobs)
        print_stats(stats)


# run main() when called directly with python3 -m app.services
if __name__ == "__main__":
    main()
