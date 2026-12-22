from enum import StrEnum
from math import ceil
from typing import Annotated, Generic, TypeVar
from urllib.parse import urlencode

from fastapi import Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")

DEFAULT_PAGE = 1
DEFAULT_PAGE_SIZE = 9
MAX_PAGE_SIZE = 100
MAX_QUERY_LENGTH = 120


class HttpMethod(StrEnum):
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    PATCH = "PATCH"
    DELETE = "DELETE"


class Link(BaseModel):
    href: str
    method: HttpMethod


class Page(BaseModel, Generic[T]):
    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)

    items: list[T]
    page: int
    page_size: int = Field(alias="pageSize")
    total_items: int = Field(alias="totalItems")
    total_pages: int = Field(alias="totalPages")
    links: dict[str, Link]


class PaginationQuery:
    def __init__(
        self,
        page: Annotated[int, Query(ge=1)] = DEFAULT_PAGE,
        page_size: Annotated[
            int, Query(alias="pageSize", ge=1, le=MAX_PAGE_SIZE)
        ] = DEFAULT_PAGE_SIZE,
        q: Annotated[str | None, Query(max_length=MAX_QUERY_LENGTH)] = None,
    ) -> None:
        self.page = page
        self.page_size = page_size
        # Treat whitespace-only searches as omitted so pagination links and SQL
        # filtering share one canonical representation.
        normalized = q.strip() if q is not None else None
        self.q = normalized or None


PaginationParams = Annotated[PaginationQuery, Depends(PaginationQuery)]


def calculate_total_pages(total_items: int, page_size: int) -> int:
    if total_items == 0:
        return 0
    return ceil(total_items / page_size)


def validate_page_in_range(page: int, total_pages: int) -> None:
    # An empty collection still serves page 1 so clients receive an empty items
    # list and zero totals rather than an error on initial load.
    if total_pages == 0:
        if page > 1:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Page is out of range for an empty collection.",
            )
        return
    if page > total_pages:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Page {page} exceeds total pages ({total_pages}).",
        )


def escape_like_pattern(query: str) -> str:
    # Escape SQL LIKE metacharacters so user search input matches literally.
    return query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _build_page_href(
    base_path: str,
    page: int,
    page_size: int,
    q: str | None,
) -> str:
    params: dict[str, int | str] = {"page": page, "pageSize": page_size}
    if q is not None:
        params["q"] = q
    return f"{base_path}?{urlencode(params)}"


def build_page_links(
    base_path: str,
    page: int,
    page_size: int,
    total_pages: int,
    q: str | None = None,
    extra_links: dict[str, Link] | None = None,
) -> dict[str, Link]:
    links: dict[str, Link] = {
        "self": Link(
            href=_build_page_href(base_path, page, page_size, q),
            method=HttpMethod.GET,
        )
    }
    # Omit unavailable navigation relations instead of emitting dead or self-
    # referential links so clients can derive controls strictly from presence.
    if total_pages > 1 and page > 1:
        links["first"] = Link(
            href=_build_page_href(base_path, 1, page_size, q),
            method=HttpMethod.GET,
        )
    if page > 1:
        links["previous"] = Link(
            href=_build_page_href(base_path, page - 1, page_size, q),
            method=HttpMethod.GET,
        )
    if page < total_pages:
        links["next"] = Link(
            href=_build_page_href(base_path, page + 1, page_size, q),
            method=HttpMethod.GET,
        )
    if total_pages > 1 and page < total_pages:
        links["last"] = Link(
            href=_build_page_href(base_path, total_pages, page_size, q),
            method=HttpMethod.GET,
        )
    if extra_links:
        links.update(extra_links)
    return links
