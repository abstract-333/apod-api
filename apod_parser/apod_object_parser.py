import os

from httpx import Client, Response
from PIL import Image

from apod.utility import DateTimeOrStr
from schema import APODData

APODResponse = dict[str, DateTimeOrStr]


def get_data(api_key: str) -> APODData:
    with Client(timeout=10.0) as client:
        response = client.get(f"https://api.nasa.gov/planetary/apod?api_key={api_key}")
        response.raise_for_status()
        return APODData(**response.json())


def get_date(response: APODData) -> str:
    date = response.date
    return date


def get_explaination(response: APODData) -> str:
    return response.explanation


def get_hdurl(response: APODData) -> str | None:
    return response.hdurl


def get_media_type(response: APODData) -> str:
    return response.media_type


def get_service_version(response: APODData) -> str:
    return response.service_version


def get_title(response: APODData) -> str:
    return response.title


def get_url(response: APODData) -> str:
    return response.url


def download_image(url: str, date: str) -> None:
    if not os.path.isfile(f"{date}.png"):
        with Client() as client:
            raw_image: Response = client.get(url)
            with open(f"{date}.jpg", "wb") as file:
                file.write(raw_image.content)

    else:
        raise FileExistsError("Image already exists.")


def convert_image(image_path: str) -> None:
    path_to_image = os.path.normpath(image_path)

    basename = os.path.basename(path_to_image)

    filename_no_extension = basename.split(".")[0]

    base_directory = os.path.dirname(path_to_image)

    with Image.open(path_to_image) as img:
        img.save(f"{base_directory}/{filename_no_extension}.png")
