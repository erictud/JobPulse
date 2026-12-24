# import all our concrete site scrapers
from app.scraping.scrapers.python_org import PythonOrgScraper
from app.scraping.scrapers.remoteok import RemoteOkScraper
from app.scraping.scrapers.weworkremotely import WeWorkRemotelyScraper


# dictionary mapping source names to their scraper classes
SCRAPERS = {
    "python_org": PythonOrgScraper,  # python.org job board
    "remoteok": RemoteOkScraper,  # remoteok job board
    "weworkremotely": WeWorkRemotelyScraper,  # we work remotely job board
}


# return a list of all available source names
def list_sources():
    # convert the dictionary keys into a list
    return list(SCRAPERS.keys())


# create one scraper object by name
def get_scraper(source_name):
    # clean up the name just in case
    name = source_name.strip().lower()
    # check if the scraper exists in our dictionary
    if name not in SCRAPERS:
        # raise a simple error if not found
        raise ValueError("Unknown scraper: " + source_name)
    # create and return a new instance of that scraper
    return SCRAPERS[name]()


# run multiple scrapers and combine all jobs without duplicates
def scrape_all(sources=None, existing_keys=None):
    # if no sources were specified, scrape all of them
    if sources is None:
        sources = list_sources()

    # keep track of job keys we already collected
    seen_keys = set()
    # add any keys passed from outside (like from the database)
    if existing_keys is not None:
        for k in existing_keys:
            seen_keys.add(k)

    # list that will hold all scraped jobs from every site
    all_jobs = []

    # loop through each selected source name
    for source_name in sources:
        # skip unknown source names safely
        if source_name.strip().lower() not in SCRAPERS:
            print("Skipping unknown source:", source_name)
            continue
        # create the scraper object
        scraper = get_scraper(source_name)
        # run the scraper and pass the keys we already saw
        jobs = scraper.scrape(existing_keys=seen_keys)
        # add the new jobs to our combined list and remember their keys
        for job in jobs:
            seen_keys.add(job.get_key())
            all_jobs.append(job)

    # return all collected jobs
    return all_jobs
