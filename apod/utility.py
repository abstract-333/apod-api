"""
Split off some library functions for easier testing and code management.

Created on Mar 24, 2017

@author=bathomas @email=brian.a.thomas@nasa.gov
"""

from datetime import date, datetime, timedelta
import json
import logging
import re

from httpx import Client, Response, HTTPError
from bs4 import BeautifulSoup

# import urllib.request
DateTimeOrStr = datetime | str | None

LOG = logging.getLogger(__name__)
logging.basicConfig(level=logging.WARN)

# location of backing APOD service
BASE = "https://apod.nasa.gov/apod/"


# function for getting video thumbnails
def _get_thumbs(data: bool) -> str:
    global video_thumb
    if "youtube" in data or "youtu.be" in data:
        # get ID from YouTube URL
        youtube_id_regex = re.compile(
            r"(?:(?<=(v|V)/)|(?<=be/)|(?<=(\?|\&)v=)|(?<=embed/))([\w-]+)"
        )
        video_id = youtube_id_regex.findall(data)
        video_id = (
            "".join("".join(elements) for elements in video_id)
            .replace("?", "")
            .replace("&", "")
        )
        # get URL of thumbnail
        video_thumb = "https://img.youtube.com/vi/" + video_id + "/0.jpg"
    elif "vimeo" in data:
        # get ID from Vimeo URL
        vimeo_id_regex = re.compile(r"(?:/video/)(\d+)")
        vimeo_id = vimeo_id_regex.findall(data)[0]
        # make an API call to get thumbnail URL
        vimeo_request = http.request(
            "GET", "https://vimeo.com/api/v2/video/" + vimeo_id + ".json"
        )
        data = json.loads(vimeo_request.data.decode("utf-8"))
        video_thumb = data[0]["thumbnail_large"]
    else:
        # the thumbs parameter is True, but the APOD for the date is not a video, output nothing
        video_thumb = ""

    return video_thumb


# function that returns only last URL if there are multiple URLs stacked together
def _get_last_url(data: str) -> str:
    regex = re.compile("(?:.(?!http[s]?://))+$")
    return regex.findall(data)[0]


def _get_apod_chars(dt: datetime, thumbs: bool) -> dict[str, DateTimeOrStr] | None:
    media_type = "image"
    if dt:
        date_str = dt.strftime("%y%m%d")
        apod_url = "%sap%s.html" % (BASE, date_str)
    else:
        apod_url = "%sastropix.html" % BASE
    LOG.debug("OPENING URL:" + apod_url)
    with Client() as client:
        res: Response = client.get(apod_url)

        if res.status_code == 404:
            return None
            # LOG.error(f'No APOD entry for URL: {apod_url}')
            # default_obj_path = 'static/default_apod_object.json'
            # LOG.debug(f'Loading default APOD response from {default_obj_path}')
            # with open(default_obj_path, 'r') as f:
            #     default_obj_props = json.load(f)

            # default_obj_props['date'] = dt.strftime('%Y-%m-%d')

            # return default_obj_props

    soup = BeautifulSoup(res.text, "html.parser")
    LOG.debug("getting the data url")
    hd_data = None
    if soup.img:
        # it is an image, so get both the low- and high-resolution data
        data = BASE + str(soup.img["src"])
        hd_data = data

        LOG.debug("getting the link for hd_data")
        for link in soup.find_all("a", href=True):
            if link["href"] and str(link["href"]).startswith("image"):
                hd_data = BASE + str(link["href"])
                break
    elif soup.iframe:
        # its a video
        media_type = "video"
        data = soup.iframe["src"]
    elif soup.video:
        # its an HTML5 video <video> tag
        media_type = "video"
        data = ""
        source_tag = soup.video.find("source")
        if source_tag:
            data = BASE + str(source_tag.get("src"))

    else:
        # it is neither image nor video, output empty urls
        media_type = "other"
        data = ""

    props: dict[str, DateTimeOrStr] = {}

    props["explanation"] = _explanation(soup)
    props["title"] = _title(soup)
    copyright_text = _copyright(soup)
    if copyright_text:
        props["copyright"] = copyright_text
    props["media_type"] = media_type
    if data:
        props["url"] = _get_last_url(data)
    if dt:
        props["date"] = dt.strftime("%Y-%m-%d")
    else:
        props["date"] = _date(soup)

    if hd_data:
        props["hdurl"] = _get_last_url(hd_data)

    if thumbs and media_type == "video":
        props["thumbnail_url"] = _get_thumbs(data)

    return props


def _title(soup: BeautifulSoup):
    """
    Accepts a BeautifulSoup object for the APOD HTML page and returns the
    APOD image title.  Highly idiosyncratic with adaptations for different
    HTML structures that appear over time.
    """
    LOG.debug("getting the title")
    try:
        # Handler for later APOD entries
        number_of_center_elements = len(soup.find_all("center"))
        if number_of_center_elements == 2:
            center_selection = soup.find_all("center")[0]
            bold_selection = center_selection.find_all("b")[0]
            title = bold_selection.text.strip()
            try:
                title: str = title.encode().decode()
            except Exception as ex:
                LOG.error(str(ex))
        else:
            center_selection = soup.find_all("center")[1]
            bold_selection = center_selection.find_all("b")[0]
            title = bold_selection.text.strip()
            try:
                title = title.encode().decode()
            except Exception as ex:
                LOG.error(str(ex))

        return title
    except Exception:
        # Handler for early APOD entries
        text: str = soup.title.text.split(" - ")[-1]
        title: str = text.strip()
        try:
            title = title.encode().decode()
        except Exception as ex:
            LOG.error(str(ex))

        return title


def _copyright(soup: BeautifulSoup) -> str:
    """
    Accepts a BeautifulSoup object for the APOD HTML page and returns the
    APOD image copyright.  Highly idiosyncratic with adaptations for different
    HTML structures that appear over time.
    """
    LOG.debug("getting the copyright")
    try:
        # Handler for later APOD entries
        # There's no uniform handling of copyright (sigh). Well, we just have to
        # try every stinking text block we find...

        copyright_text: str = ""
        use_next: bool = False
        for element in soup.find_all("a", string=True):
            # LOG.debug("TEXT: "+element.text)

            if use_next:
                copyright_text = element.text.strip()
                break

            if "Copyright" in element.text:
                LOG.debug("Found Copyright text:" + str(element.text))
                use_next = True

        if not copyright_text:
            for element in soup.find_all(["b", "a"], string=True):
                # search text for explicit match
                if "Copyright" in element.text:
                    LOG.debug("Found Copyright text:" + str(element.text))
                    # pull the copyright from the link text which follows
                    sibling = element.next_sibling
                    stuff = ""
                    while sibling:
                        try:
                            stuff = stuff + sibling.text
                        except Exception:
                            pass
                        sibling = sibling.next_sibling

                    if stuff:
                        copyright_text = stuff.strip()

        if copyright_text:
            try:
                copyright_text = copyright_text.encode().decode()
            except Exception as ex:
                LOG.error(str(ex))

        return copyright_text

    except Exception as ex:
        LOG.error(str(ex))
        raise ValueError("Unsupported schema for given date.")


def _explanation(soup: BeautifulSoup):
    """
    Accepts a BeautifulSoup object for the APOD HTML page and returns the
    APOD image explanation.  Highly idiosyncratic.
    """
    # Handler for later APOD entries
    LOG.debug("getting the explanation")
    s = soup.find_all("p")[2].text
    s = s.replace("\n", " ")
    s = s.replace("  ", " ")
    s = s.strip(" ").strip("Explanation: ")
    s = s.split(" Tomorrow's picture")[0]
    s = s.strip(" ")
    if s == "":
        # Handler for earlier APOD entries
        texts = [x.strip() for x in soup.text.split("\n")]
        try:
            begin_idx = texts.index("Explanation:") + 1
        except ValueError as e:
            # Rare case where "Explanation:" is not on its own line
            explanation_line = [x for x in texts if "Explanation:" in x]
            if len(explanation_line) == 1:
                begin_idx = texts.index(explanation_line[0])
                texts[begin_idx] = texts[begin_idx][12:].strip()
            else:
                raise e

        idx = texts[begin_idx:].index("")
        s = " ".join(texts[begin_idx : begin_idx + idx])

    try:
        s = s.encode().decode()
    except Exception as ex:
        LOG.error(str(ex))

    return s


def _date(soup: BeautifulSoup) -> str:
    """
    Accepts a BeautifulSoup object for the APOD HTML page and returns the
    date of the APOD image.
    """
    LOG.debug("getting the date from soup data.")
    _today = date.today()
    for line in soup.text.split("\n"):
        today_year = str(_today.year)
        yesterday_year = str((_today - timedelta(days=1)).year)
        # Looks for the first line that starts with the current year.
        # This also checks yesterday's year so it doesn't break on January 1st at 00:00 UTC
        # before apod.nasa.gov uploads a new image.
        if line.startswith(today_year) or line.startswith(yesterday_year):
            LOG.debug("found possible date match: " + line)
            # takes apart the date string and turns it into a datetime
            try:
                year, month, day = line.split()
                year = int(year)
                month = [
                    "january",
                    "february",
                    "march",
                    "april",
                    "may",
                    "june",
                    "july",
                    "august",
                    "september",
                    "october",
                    "november",
                    "december",
                ].index(month.lower()) + 1
                day = int(day)
                return date(year=year, month=month, day=day).strftime("%Y-%m-%d")
            except:
                LOG.debug("unable to retrieve date from line: " + line)
    raise Exception("Date not found in soup data.")


def parse_apod(
    dt: datetime, use_default_today_date: bool = False, thumbs: bool = False
) -> dict[str, DateTimeOrStr] | None:
    """
    Accepts a date in '%Y-%m-%d' format. Returns the URL of the APOD image
    of that day, noting that
    """

    LOG.debug("apod chars called date:" + str(dt))

    try:
        return _get_apod_chars(dt, thumbs)

    except Exception as ex:
        # handle edge case where the service local time
        # miss-matches with 'todays date' of the underlying APOD
        # service (can happen because they are deployed in different
        # timezones). Use the fallback of prior day's date

        if use_default_today_date and dt:
            # try to get the day before
            dt -= timedelta(days=1)
            return _get_apod_chars(dt, thumbs)
        else:
            # pass exception up the call stack
            LOG.error(str(ex))
            raise Exception(ex)


def get_concepts(text: str, apikey: str):
    """
    Returns the concepts associated with the text, interleaved with integer
    keys indicating the index.
    """
    cbase = "http://access.alchemyapi.com/calls/text/TextGetRankedConcepts"

    params = {"outputMode": "json", "apikey": apikey, "text": text}

    try:
        LOG.debug("Getting response")
        # 1. Use a context manager for the client
        with Client() as client:
            # 2. Call .get() correctly and use .json() method
            res = client.get(cbase, params=params)
            res.raise_for_status()  # 3. Check for HTTP errors (404, 500, etc.)

            data = res.json()

            # 4. Use list comprehension to get the text
            clist = [concept["text"] for concept in data.get("concepts", [])]

            # 5. Use enumerate for cleaner key-value mapping
            return {i: concept for i, concept in enumerate(clist)}

    except HTTPError as exc:
        # Specific error handling for network issues
        raise ValueError(f"Network error occurred: {exc}")
    except KeyError as exc:
        # Specific error handling if the API format changes
        raise ValueError(f"Unexpected API response format: Missing key {exc}")
