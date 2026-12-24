# import BeautifulSoup to parse the html page
from bs4 import BeautifulSoup

# import BaseScraper so this scraper follows the common structure
from app.scraping.base import BaseScraper
# import ScrapedJob to store each extracted job
from app.scraping.models import ScrapedJob
# import helper functions for cleaning text, urls, work mode, and skills
from app.scraping.normalizer import clean_text, find_skills, fix_url, get_work_mode


# scraper for the python.org jobs page
class PythonOrgScraper(BaseScraper):
    # short name for this source
    source_name = "python_org"
    # base website url
    base_url = "https://www.python.org"
    # jobs page url
    default_url = "https://www.python.org/jobs/"

    # parse the python.org html and return a list of ScrapedJob objects
    def parse_html(self, html):
        # create a soup object from the html string
        soup = BeautifulSoup(html, "html.parser")
        # empty list where we collect all jobs
        jobs = []

        # find every job <li> item inside the recent jobs list
        items = soup.select("ol.list-recent-jobs > li")
        # loop over each job item on the page
        for item in items:
            # find the <a> tag that has the job title and link
            link_tag = item.select_one("h2.listing-company a")
            # if there is no link, skip this item
            if link_tag is None:
                continue

            # extract and clean the job title text
            title = clean_text(link_tag.get_text())
            # get the href link and turn it into a full clean url
            url = fix_url(link_tag.get("href"), self.base_url)
            # skip if title or url is missing
            if title == "" or url == "":
                continue

            # find the company name inside the listing-company-name span
            company = "Unknown Company"
            # get the span containing the company text
            company_span = item.select_one("span.listing-company-name")
            # if we found the span, get direct text pieces from it
            if company_span is not None:
                # collect non-empty direct text nodes (the company name is the last one)
                parts = []
                for text_node in company_span.find_all(string=True, recursive=False):
                    cleaned = clean_text(text_node)
                    if cleaned != "":
                        parts.append(cleaned)
                # if we got at least one text piece, use the last one as company name
                if len(parts) > 0:
                    company = parts[-1]

            # find the location span
            location_tag = item.select_one("span.listing-location")
            # read the location text or use a default value
            if location_tag is not None:
                location = clean_text(location_tag.get_text())
            else:
                location = "Unspecified"

            # find the job type tags (comma separated on python.org)
            tags = []
            # look for the span with job types
            job_type_tag = item.select_one("span.listing-job-type")
            # split the tags by comma if the span exists
            if job_type_tag is not None:
                for part in job_type_tag.get_text().split(","):
                    t = clean_text(part)
                    if t != "":
                        tags.append(t)

            # combine title, location and tags to guess Remote / Hybrid / On-site
            context = title + " " + location + " " + " ".join(tags)
            # detect the work mode (default to On-site for python.org if not specified)
            work_mode = get_work_mode(context, default="On-site")
            # extract skills (always include Python since it is python.org)
            skills = find_skills("Python " + title, extra_tags=tags)

            # build the ScrapedJob object
            job = ScrapedJob(
                title=title,  # job title
                company=company,  # company name
                location=location,  # location text
                work_mode=work_mode,  # Remote / Hybrid / On-site
                skills=skills,  # list of detected skills
                url=url,  # full job url
                source=self.source_name,  # "python_org"
            )
            # add the job to our result list
            jobs.append(job)

        # return all scraped jobs
        return jobs
