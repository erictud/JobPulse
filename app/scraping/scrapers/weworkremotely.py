# import BeautifulSoup to parse the html page
from bs4 import BeautifulSoup

# import BaseScraper parent class
from app.scraping.base import BaseScraper
# import ScrapedJob model
from app.scraping.models import ScrapedJob
# import helper functions from normalizer
from app.scraping.normalizer import clean_text, find_skills, fix_url, get_work_mode


# scraper for We Work Remotely programming jobs
class WeWorkRemotelyScraper(BaseScraper):
    # short name for this source
    source_name = "weworkremotely"
    # main website domain
    base_url = "https://weworkremotely.com"
    # programming jobs category url
    default_url = "https://weworkremotely.com/categories/remote-programming-jobs"

    # parse the html page and return a list of ScrapedJob objects
    def parse_html(self, html):
        # create soup parser from html string
        soup = BeautifulSoup(html, "html.parser")
        # list to store all found jobs
        jobs = []

        # select every list item inside job sections
        items = soup.select("section.jobs ul > li")
        # loop over every list item
        for item in items:
            # get the classes on this <li>
            classes = item.get("class") or []
            # skip "view-all" buttons and ads
            if "view-all" in classes or "ad" in classes:
                continue

            # look for the anchor tag that links to /remote-jobs/
            job_link = None
            for a in item.select("a"):
                href = a.get("href") or ""
                if "/remote-jobs/" in href:
                    job_link = a
                    break
            # skip if we did not find a job link
            if job_link is None:
                continue

            # find the title and company elements
            title_tag = item.select_one("span.title")
            company_tag = item.select_one("span.company")
            # skip if either one is missing
            if title_tag is None or company_tag is None:
                continue

            # extract and clean title, company and url
            title = clean_text(title_tag.get_text())
            company = clean_text(company_tag.get_text())
            url = fix_url(job_link.get("href"), self.base_url)
            # skip if any required field is empty
            if title == "" or company == "" or url == "":
                continue

            # find the region/location span if present
            region_tag = item.select_one("span.region")
            if region_tag is not None:
                location = clean_text(region_tag.get_text())
            else:
                location = "Remote / Worldwide"

            # collect any skill tag spans on the card
            tags = []
            for tag_el in item.select("span.tag"):
                t = clean_text(tag_el.get_text())
                if t != "":
                    tags.append(t)

            # detect work mode (default to Remote for this website)
            work_mode = get_work_mode(title + " " + location, default="Remote")
            # find tech skills from title and tags
            skills = find_skills(title, extra_tags=tags)

            # create the ScrapedJob object
            job = ScrapedJob(
                title=title,  # job title
                company=company,  # company name
                location=location,  # location or region
                work_mode=work_mode,  # usually Remote
                skills=skills,  # list of detected skills
                url=url,  # full job link
                source=self.source_name,  # "weworkremotely"
            )
            # add job to our list
            jobs.append(job)

        # return all scraped jobs
        return jobs
