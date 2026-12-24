# helper function to read a field from either a ScrapedJob object or a dictionary
def _get_field(job, field_name, default=""):
    # if job is a dict, use .get()
    if isinstance(job, dict):
        return job.get(field_name, default)
    # otherwise read the attribute from the ScrapedJob object
    return getattr(job, field_name, default)


# helper function to sort a dictionary of {name: count} from highest count to lowest
def _sort_counts(counts_dict, top_n=10):
    # turn the dictionary into a list of (name, count) pairs
    items = list(counts_dict.items())
    # sort by count descending, and alphabetically by name if there is a tie
    items.sort(key=lambda pair: (-pair[1], pair[0].lower()))
    # return only the top N items
    return items[:top_n]


# service class that calculates IT job market statistics
class StatisticsService:
    # count which technologies / skills appear most often across all jobs
    def get_top_skills(self, jobs, top_n=10):
        # dictionary to count how many jobs ask for each skill
        skill_counts = {}
        # loop over every job
        for job in jobs:
            # read the skills list from the job
            skills = _get_field(job, "skills", [])
            # if skills happened to be stored as a comma-separated string, split it
            if isinstance(skills, str):
                skills = [s.strip() for s in skills.split(",") if s.strip() != ""]

            # use a set so a single job does not count the same skill twice
            seen_in_job = set()
            for skill in skills:
                name = skill.strip()
                if name == "" or name.lower() in seen_in_job:
                    continue
                seen_in_job.add(name.lower())
                # increase the count for this skill
                skill_counts[name] = skill_counts.get(name, 0) + 1

        # return the top N skills as a list of (skill_name, count) pairs
        return _sort_counts(skill_counts, top_n=top_n)

    # count how many jobs are Remote, Hybrid, On-site, or Unknown
    def get_work_mode_counts(self, jobs):
        # start with a dictionary holding counts for each work mode
        counts = {}
        # loop through every job
        for job in jobs:
            # read the work mode string
            mode = _get_field(job, "work_mode", "Unknown")
            # fallback to Unknown if empty
            if not mode:
                mode = "Unknown"
            # add 1 to this work mode's count
            counts[mode] = counts.get(mode, 0) + 1
        # return the counts dictionary
        return counts

    # count how many jobs came from each scraping source
    def get_source_counts(self, jobs):
        # dictionary of {source_name: count}
        counts = {}
        # loop through every job
        for job in jobs:
            # read the source name
            source = _get_field(job, "source", "unknown")
            # add 1 to this source's count
            counts[source] = counts.get(source, 0) + 1
        # return the counts dictionary
        return counts

    # find the most common job locations
    def get_top_locations(self, jobs, top_n=10):
        # dictionary of {location: count}
        counts = {}
        # loop through every job
        for job in jobs:
            # read and trim the location string
            loc = str(_get_field(job, "location", "Unspecified")).strip()
            if loc == "":
                loc = "Unspecified"
            # increase count for this location
            counts[loc] = counts.get(loc, 0) + 1
        # return top N locations sorted by count
        return _sort_counts(counts, top_n=top_n)

    # find the companies with the most open job listings
    def get_top_companies(self, jobs, top_n=10):
        # dictionary of {company: count}
        counts = {}
        # loop through every job
        for job in jobs:
            # read and trim the company name
            company = str(_get_field(job, "company", "Unknown Company")).strip()
            if company == "":
                company = "Unknown Company"
            # increase count for this company
            counts[company] = counts.get(company, 0) + 1
        # return top N companies sorted by count
        return _sort_counts(counts, top_n=top_n)

    # calculate all market statistics at once in a single dictionary
    def calculate_all_stats(self, jobs, top_n=10):
        # compute and return every stat so templates or CLI can display them easily
        return {
            "total_jobs": len(jobs),  # total number of jobs analyzed
            "top_skills": self.get_top_skills(jobs, top_n=top_n),  # most requested technologies
            "work_modes": self.get_work_mode_counts(jobs),  # Remote / Hybrid / On-site split
            "sources": self.get_source_counts(jobs),  # jobs per job board
            "top_locations": self.get_top_locations(jobs, top_n=top_n),  # top cities / regions
            "top_companies": self.get_top_companies(jobs, top_n=top_n),  # top hiring companies
        }
