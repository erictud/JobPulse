# import BeautifulSoup to parse the html page
from bs4 import BeautifulSoup

# import BaseScraper parent class
from app.scraping.base import BaseScraper
# import ScrapedJob model
from app.scraping.models import ScrapedJob
# import helper functions from normalizer
from app.scraping.normalizer import clean_text, find_skills, fix_url, get_work_mode


# scraper for RemoteOK developer job listings
class RemoteOkScraper(BaseScraper):
    # short name for this source
    source_name = "remoteok"
    # main domain
    base_url = "https://remoteok.com"
    # default page to scrape
    default_url = "https://remoteok.com/remote-dev-jobs"

    # parse the html from remoteok and extract jobs
    def parse_html(self, html):
        # create BeautifulSoup parser
        soup = BeautifulSoup(html, "html.parser")
        # list to store extracted jobs
        jobs = []

        # select every table row with class "job"
        rows = soup.select("tr.job")
        # loop over every job row
        for row in rows:
            # get the css classes of the row
            classes = row.get("class") or []
            # skip ads, closed jobs, or placeholder rows
            if "ad" in classes or "closed" in classes or "placeholder" in classes:
                continue

            # find the job title inside h2
            title_tag = row.select_one("td.company h2")
            # find the company name inside h3
            company_tag = row.select_one("td.company h3")
            # skip row if title or company is missing
            if title_tag is None or company_tag is None:
                continue

            # clean the title and company text
            title = clean_text(title_tag.get_text())
            company = clean_text(company_tag.get_text())

            # try to read the link from the data-href attribute first
            href = row.get("data-href")
            # if data-href is missing, look for an <a> tag inside the row
            if not href:
                link_tag = row.select_one("a.preventLink")
                if link_tag is not None:
                    href = link_tag.get("href")
            # build the full clean url
            url = fix_url(href, self.base_url)

            # skip if any important field is empty
            if title == "" or company == "" or url == "":
                continue

            # collect locations (remoteok also puts salary in .location divs, so skip those)
            loc_parts = []
            # loop over all .location badges in the row
            for badge in row.select("td.company .location"):
                text = clean_text(badge.get_text())
                # skip empty text or salary badges containing money symbols
                if text == "" or "$" in text or "€" in text or "£" in text:
                    continue
                loc_parts.append(text)
            # join locations or default to Worldwide
            if len(loc_parts) > 0:
                location = ", ".join(loc_parts)
            else:
                location = "Worldwide"

            # extract skill tags from the tags column
            tags = []
            for tag_el in row.select("td.tags .tag h3"):
                t = clean_text(tag_el.get_text())
                if t != "":
                    tags.append(t)

            # detect work mode (default is Remote since this is RemoteOK)
            work_mode = get_work_mode(title + " " + location, default="Remote")
            # extract skills from title and tags
            skills = find_skills(title, extra_tags=tags)

            # create the ScrapedJob object
            job = ScrapedJob(
                title=title,  # job title
                company=company,  # company name
                location=location,  # location text
                work_mode=work_mode,  # usually Remote
                skills=skills,  # list of skills
                url=url,  # link to job post
                source=self.source_name,  # "remoteok"
            )
            # add job to our list
            jobs.append(job)

        # return all extracted jobs
        return jobs
