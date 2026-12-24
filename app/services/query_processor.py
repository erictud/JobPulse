# import math so we can calculate total pages for pagination
import math


# list of allowed sorting options for job search results
VALID_SORT_OPTIONS = ["newest", "oldest", "title", "company"]


# clean and normalize the work_mode value coming from a search form dropdown
def normalize_work_mode(raw_work_mode):
    # convert to lowercase and trim spaces
    val = str(raw_work_mode or "").strip().lower()
    # treat empty, "all", or "any" as no work mode filter
    if val == "" or val == "all" or val == "any":
        return ""
    # match the three standard work modes
    if val == "remote":
        return "Remote"
    if val == "hybrid":
        return "Hybrid"
    if val == "on-site" or val == "onsite":
        return "On-site"
    # return whatever was entered (trimmed) if it is something custom
    return str(raw_work_mode).strip()


# clean and split raw keyword input into a list of unique keywords
def parse_keywords(raw_keywords):
    # replace commas with spaces so both "python, docker" and "python docker" work
    text = str(raw_keywords or "").replace(",", " ")
    # list for unique cleaned keywords
    keywords = []
    # track lowercase versions to skip duplicate keywords
    seen = set()

    # loop through each word
    for word in text.split():
        cleaned = word.strip()
        low = cleaned.lower()
        if cleaned != "" and low not in seen:
            seen.add(low)
            keywords.append(cleaned)

    # return the deduplicated list of keywords
    return keywords


# turn raw user search inputs into a clean, validated search query dictionary
def parse_search_query(
    raw_keywords="",
    raw_location="",
    raw_work_mode="",
    raw_source="",
    sort_by="newest",
    page=1,
    per_page=10,
):
    # parse keywords into a clean list and a display string
    keyword_list = parse_keywords(raw_keywords)
    keywords_str = ", ".join(keyword_list)

    # clean location and source strings
    location = str(raw_location or "").strip()
    source = str(raw_source or "").strip().lower()
    if source == "all" or source == "any":
        source = ""

    # normalize work mode dropdown value
    work_mode = normalize_work_mode(raw_work_mode)

    # check that sort_by is valid, otherwise default to newest
    sort_val = str(sort_by or "newest").strip().lower()
    if sort_val not in VALID_SORT_OPTIONS:
        sort_val = "newest"

    # make sure page is at least 1
    try:
        page_num = int(page)
    except (TypeError, ValueError):
        page_num = 1
    if page_num < 1:
        page_num = 1

    # make sure per_page is between 1 and 100
    try:
        per_page_num = int(per_page)
    except (TypeError, ValueError):
        per_page_num = 10
    if per_page_num < 1:
        per_page_num = 10
    if per_page_num > 100:
        per_page_num = 100

    # return the normalized query dictionary
    return {
        "keywords": keywords_str,  # cleaned keywords string
        "keyword_list": keyword_list,  # list of individual keywords
        "location": location,  # cleaned location text
        "work_mode": work_mode,  # Remote / Hybrid / On-site / ""
        "source": source,  # source name or ""
        "sort_by": sort_val,  # sorting rule
        "page": page_num,  # current page number
        "per_page": per_page_num,  # number of jobs per page
    }


# sort a list of job dictionaries according to the selected sort option
def sort_jobs(jobs, sort_by="newest"):
    # copy the list so we do not modify the original list
    result = list(jobs)
    # sort oldest first (lowest id first)
    if sort_by == "oldest":
        result.sort(key=lambda j: j.get("id", 0))
    # sort alphabetically by job title
    elif sort_by == "title":
        result.sort(key=lambda j: str(j.get("title", "")).lower())
    # sort alphabetically by company name
    elif sort_by == "company":
        result.sort(key=lambda j: str(j.get("company", "")).lower())
    # default: newest first (highest id first)
    else:
        result.sort(key=lambda j: j.get("id", 0), reverse=True)
    # return the sorted list
    return result


# process a full search query: normalize inputs, search db, sort, and paginate
def run_search_query(
    search_service,
    raw_keywords="",
    raw_location="",
    raw_work_mode="",
    raw_source="",
    sort_by="newest",
    page=1,
    per_page=10,
):
    # clean and validate all incoming query inputs
    query = parse_search_query(
        raw_keywords=raw_keywords,
        raw_location=raw_location,
        raw_work_mode=raw_work_mode,
        raw_source=raw_source,
        sort_by=sort_by,
        page=page,
        per_page=per_page,
    )

    # run the database search using the normalized values
    matched_jobs = search_service.search_jobs(
        keywords=query["keywords"],
        location=query["location"],
        work_mode=query["work_mode"],
        source=query["source"],
    )

    # sort the matching jobs
    sorted_jobs = sort_jobs(matched_jobs, sort_by=query["sort_by"])

    # calculate pagination numbers
    total = len(sorted_jobs)
    total_pages = max(1, math.ceil(total / query["per_page"]))
    current_page = min(query["page"], total_pages)

    # slice out only the jobs belonging to the current page
    start_index = (current_page - 1) * query["per_page"]
    end_index = start_index + query["per_page"]
    page_items = sorted_jobs[start_index:end_index]

    # return a structured result ready for FastAPI routes and Jinja2 templates
    return {
        "items": page_items,  # jobs on the current page
        "total": total,  # total matching jobs across all pages
        "page": current_page,  # current page number
        "per_page": query["per_page"],  # jobs per page
        "total_pages": total_pages,  # total number of pages
        "query": query,  # normalized query values (handy for keeping form inputs filled)
    }
