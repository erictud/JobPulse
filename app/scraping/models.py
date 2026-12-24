# import datetime so we can store when a job was scraped
from datetime import datetime


# class that represents one scraped job listing
class ScrapedJob:
    # constructor to set all the fields of a job
    def __init__(self, title, company, location, work_mode, skills, url, source):
        # save the job title
        self.title = title
        # save the company name
        self.company = company
        # save the job location
        self.location = location
        # save the work mode (Remote, Hybrid, On-site, or Unknown)
        self.work_mode = work_mode
        # save the list of skills needed for the job
        self.skills = skills
        # save the link to the job post
        self.url = url
        # save which website the job came from
        self.source = source
        # save the current date and time as a string
        self.scraped_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # helper method to create a key used for checking duplicate jobs
    def get_key(self):
        # if we have a url, use it in lowercase as the unique key
        if self.url != "":
            return self.url.strip().lower()
        # otherwise combine title, company and location as a backup key
        return (self.title + "|" + self.company + "|" + self.location).lower()

    # convert the job object into a normal python dictionary
    def to_dict(self):
        # return all job fields in a dictionary
        return {
            "title": self.title,  # job title
            "company": self.company,  # company name
            "location": self.location,  # city or remote region
            "work_mode": self.work_mode,  # Remote / Hybrid / On-site
            "skills": self.skills,  # list of detected skills
            "url": self.url,  # link to job posting
            "source": self.source,  # name of the website
            "scraped_at": self.scraped_at,  # timestamp when scraped
        }
