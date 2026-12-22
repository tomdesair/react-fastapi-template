from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.config import API_V1_PREFIX
from backend.counters.models import Counter
from backend.hateoas import HttpMethod, Link

COUNTERS_COLLECTION_PATH = f"{API_V1_PREFIX}/counters"


class CounterCreate(BaseModel):
    color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")

    @field_validator("color")
    @classmethod
    def normalize_color(cls, color: str) -> str:
        # SQLite string uniqueness is case-sensitive by default. Canonicalizing
        # colors prevents #FF0000 and #ff0000 from bypassing the uniqueness
        # guarantee intended by the counter API.
        return color.lower()


class CounterIncrement(BaseModel):
    # The upper bound prevents a single request from causing an unexpectedly
    # large jump while still allowing useful bulk increments.
    amount: int = Field(default=1, ge=1, le=1_000_000)


class CounterRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    color: str
    value: int
    links: dict[str, Link]


def serialize_counter(counter: Counter) -> CounterRead:
    item_href = f"{COUNTERS_COLLECTION_PATH}/{counter.id}"
    # Emit same-origin relative relations for every action currently valid on
    # this counter so clients follow server links instead of building URLs.
    return CounterRead(
        id=counter.id,
        color=counter.color,
        value=counter.value,
        links={
            "self": Link(href=item_href, method=HttpMethod.GET),
            "collection": Link(href=COUNTERS_COLLECTION_PATH, method=HttpMethod.GET),
            "increment": Link(href=f"{item_href}/increment", method=HttpMethod.POST),
            "delete": Link(href=item_href, method=HttpMethod.DELETE),
        },
    )
