# import csv and json from the python standard library
import csv
import json
# import os so we can create the output folder if it does not exist
import os


# column names for the exported csv file
CSV_COLUMNS = [
    "title",
    "company",
    "location",
    "work_mode",
    "skills",
    "url",
    "source",
    "scraped_at",
]


# save a list of ScrapedJob objects into a csv file
def export_to_csv(jobs, output_path):
    # get the folder part of the output path
    folder = os.path.dirname(output_path)
    # create the folder if it does not exist yet
    if folder != "":
        os.makedirs(folder, exist_ok=True)

    # open the csv file for writing with utf-8 encoding
    with open(output_path, "w", encoding="utf-8", newline="") as f:
        # create a csv writer that writes dictionaries
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        # write the first header row
        writer.writeheader()
        # loop over every job and write one row per job
        for job in jobs:
            writer.writerow({
                "title": job.title,  # job title
                "company": job.company,  # company name
                "location": job.location,  # job location
                "work_mode": job.work_mode,  # Remote / Hybrid / On-site
                "skills": ", ".join(job.skills),  # join skills list with commas
                "url": job.url,  # link to job
                "source": job.source,  # source website name
                "scraped_at": job.scraped_at,  # date and time scraped
            })

    # return how many jobs were saved
    return len(jobs)


# save a list of ScrapedJob objects into a json file
def export_to_json(jobs, output_path):
    # get the folder part of the output path
    folder = os.path.dirname(output_path)
    # create the folder if needed
    if folder != "":
        os.makedirs(folder, exist_ok=True)

    # convert every job object into a dictionary
    data = []
    for job in jobs:
        data.append(job.to_dict())

    # write the list of dictionaries as nicely indented json
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    # return how many jobs were saved
    return len(jobs)
