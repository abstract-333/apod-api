from dataclasses import dataclass


@dataclass
class APODData:
    date: str
    explanation: str
    media_type: str
    copyright: str
    title: str
    url: str
    service_version: str = "v1"
    hdurl: str | None = None

    @property
    def is_image(self) -> bool:
        return self.media_type == "image"
