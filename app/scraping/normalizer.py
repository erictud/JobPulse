# import urljoin so we can turn relative links like /jobs/123 into full links
from urllib.parse import urljoin


# list of common tech skills we look for in job titles and tags
SKILLS_LIST = [
    "Python",
    "FastAPI",
    "Django",
    "Flask",
    "JavaScript",
    "TypeScript",
    "React",
    "Vue",
    "Angular",
    "Node.js",
    "Java",
    "Spring",
    "Kotlin",
    "C#",
    ".NET",
    "C++",
    "Go",
    "Rust",
    "PHP",
    "Ruby",
    "SQL",
    "PostgreSQL",
    "MySQL",
    "SQLite",
    "MongoDB",
    "Redis",
    "Docker",
    "Kubernetes",
    "AWS",
    "Azure",
    "GCP",
    "Linux",
    "Git",
    "CI/CD",
    "GraphQL",
    "REST",
    "Terraform",
    "Machine Learning",
    "DevOps",
    "HTML",
    "CSS",
]


# remove extra spaces and newlines from a string
def clean_text(text):
    # if text is None or empty, just return an empty string
    if not text:
        return ""
    # split by any whitespace and join back with single spaces
    return " ".join(text.split()).strip()


# turn a relative url into a full url and remove tracking stuff after ?
def fix_url(url, base_url=""):
    # clean up whitespace first
    url = clean_text(url)
    # if the url is empty, return empty string
    if url == "":
        return ""
    # join with the website base url if provided
    if base_url != "":
        url = urljoin(base_url, url)
    # remove query params like ?utm_source=... so duplicate links match
    if "?" in url:
        url = url.split("?")[0]
    # remove anchor part like #apply if it exists
    if "#" in url:
        url = url.split("#")[0]
    # remove trailing slash at the end of the url
    url = url.rstrip("/")
    # return the cleaned url
    return url


# guess if a job is Remote, Hybrid, or On-site from some text
def get_work_mode(text, default="Unknown"):
    # convert text to lowercase so checking is easier
    low = clean_text(text).lower()
    # check if the word hybrid appears
    if "hybrid" in low:
        return "Hybrid"
    # check if any remote keywords appear
    if "remote" in low or "work from home" in low or "anywhere" in low:
        return "Remote"
    # check if any on-site keywords appear
    if "on-site" in low or "onsite" in low or "in-office" in low:
        return "On-site"
    # if nothing matched, return the default value
    return default


# find tech skills inside job text and tags
def find_skills(text, extra_tags=None):
    # list where we store all found skills
    found = []
    # start with the main text in lowercase
    full_text = clean_text(text).lower()
    # if extra tags were passed, add them to the text too
    if extra_tags is not None:
        for tag in extra_tags:
            full_text = full_text + " " + clean_text(tag).lower()

    # pad with spaces so short words are easier to check
    padded = " " + full_text + " "
    # replace common punctuation with spaces
    for ch in [",", "(", ")", "/", ":", ";", "-", "|"]:
        padded = padded.replace(ch, " ")

    # check each known skill from our list
    for skill in SKILLS_LIST:
        # lowercase version of the skill name
        s = skill.lower()
        # check if the skill appears as a word in the text
        if (" " + s + " ") in padded:
            # avoid adding the same skill twice
            if skill not in found:
                found.append(skill)

    # also check a few common shorthand names
    if " postgres " in padded and "PostgreSQL" not in found:
        found.append("PostgreSQL")
    if " k8s " in padded and "Kubernetes" not in found:
        found.append("Kubernetes")
    if " golang " in padded and "Go" not in found:
        found.append("Go")
    if " ml " in padded and "Machine Learning" not in found:
        found.append("Machine Learning")

    # keep any extra tags that are not generic words
    skip_words = ["remote", "hybrid", "on-site", "full-time", "part-time", "contract"]
    # loop over extra tags if we have any
    if extra_tags is not None:
        for tag in extra_tags:
            # clean the tag string
            t = clean_text(tag)
            # skip empty tags, generic words, or very long strings
            if t == "" or t.lower() in skip_words or len(t) > 30:
                continue
            # check if we already added this tag (ignoring case)
            already_in = False
            for existing in found:
                if existing.lower() == t.lower():
                    already_in = True
            # if not already in the list, add it
            if not already_in:
                found.append(t)

    # return the final list of skills
    return found


# remove duplicate jobs from a list
def remove_duplicates(jobs, existing_keys=None):
    # keep a set of keys we already saw
    seen = set()
    # if we got existing keys from the database or another scraper, add them
    if existing_keys is not None:
        for k in existing_keys:
            seen.add(k)

    # list of unique jobs to return
    unique_jobs = []
    # counter for how many duplicates we skipped
    duplicates = 0

    # loop through every job
    for job in jobs:
        # get the unique key for this job
        key = job.get_key()
        # if we already saw this key, skip it
        if key in seen:
            duplicates = duplicates + 1
        else:
            # remember this key and keep the job
            seen.add(key)
            unique_jobs.append(job)

    # return both the clean list and how many duplicates were removed
    return unique_jobs, duplicates
