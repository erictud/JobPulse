# import argparse so we can pass options from the command line
import argparse

# import our scraping and export functions
from app.scraping.exporter import export_to_csv, export_to_json
from app.scraping.registry import list_sources, scrape_all


# main function that runs when you type: python3 -m app.scraping
def main():
    # create a simple argument parser
    parser = argparse.ArgumentParser(description="Scrape IT jobs and save them to CSV or JSON.")
    # optional flag to choose specific websites to scrape
    parser.add_argument("--sources", nargs="+", default=None, help="Which sites to scrape")
    # optional flag to choose where to save the output file
    parser.add_argument("-o", "--output", default="exports/scraped_jobs.csv", help="Output file path")
    # optional flag to just print available sites
    parser.add_argument("--list", action="store_true", help="Print available scraping sources")

    # parse the command line arguments
    args = parser.parse_args()

    # if --list was passed, show all available sites and stop
    if args.list:
        print("Available sources:", list_sources())
        return

    # run the selected scrapers (or all scrapers if --sources was not given)
    jobs = scrape_all(sources=args.sources)

    # check if the user asked for a json file or a csv file
    if args.output.endswith(".json"):
        # save jobs as json
        count = export_to_json(jobs, args.output)
    else:
        # save jobs as csv
        count = export_to_csv(jobs, args.output)

    # print where the file was saved
    print(f"Saved {count} jobs to {args.output}")


# only run main() if this file is executed directly
if __name__ == "__main__":
    main()
