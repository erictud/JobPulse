# import requests so we can download web pages
import requests

# import our duplicate remover function
from app.scraping.normalizer import remove_duplicates


# base class that every job website scraper inherits from
class BaseScraper:
    # name of the job site (subclasses overwrite this)
    source_name = ""
    # main domain of the website
    base_url = ""
    # page url that we scrape by default
    default_url = ""

    # constructor to set default request settings
    def __init__(self, timeout=15):
        # how many seconds to wait before giving up on a request
        self.timeout = timeout
        # basic browser header so websites do not immediately block us
        self.headers = {
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36"
        }

    # download the html text from a url
    def fetch_html(self, url=None):
        # use the default url if no custom url was passed
        if url is None:
            url = self.default_url
        # send an http get request to the website
        response = requests.get(url, headers=self.headers, timeout=self.timeout)
        # raise an error if the status code is 4xx or 5xx
        response.raise_for_status()
        # return the html content as a string
        return response.text

    # each subclass must write its own parse_html method
    def parse_html(self, html):
        # raise an error if someone forgets to implement this
        raise NotImplementedError("Subclasses must implement parse_html()")

    # main method that downloads the page, parses jobs, and removes duplicates
    def scrape(self, url=None, existing_keys=None):
        # try to fetch and parse the website
        try:
            # download the html page
            html = self.fetch_html(url)
            # parse the html into ScrapedJob objects
            raw_jobs = self.parse_html(html)
            # remove duplicate jobs
            jobs, dup_count = remove_duplicates(raw_jobs, existing_keys)
            # print a quick summary in the terminal
            print(f"[{self.source_name}] found {len(jobs)} jobs (removed {dup_count} duplicates)")
            # return the unique jobs list
            return jobs
        except Exception as e:
            # print the error so we know what went wrong without crashing everything
            print(f"[{self.source_name}] error while scraping: {e}")
            # return an empty list if scraping failed
            return []
