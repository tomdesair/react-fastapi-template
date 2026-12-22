from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.counters.models import Counter
from backend.counters.schemas import (
    COUNTERS_COLLECTION_PATH,
    CounterCreate,
    CounterIncrement,
    CounterRead,
    serialize_counter,
)
from backend.database import get_database_session
from backend.hateoas import (
    HttpMethod,
    Link,
    Page,
    PaginationParams,
    build_page_links,
    calculate_total_pages,
    escape_like_pattern,
    validate_page_in_range,
)

router = APIRouter(prefix=COUNTERS_COLLECTION_PATH, tags=["counters"])
DatabaseSession = Annotated[Session, Depends(get_database_session)]


@router.get("", response_model=Page[CounterRead])
def list_counters(
    pagination: PaginationParams,
    session: DatabaseSession,
) -> Page[CounterRead]:
    filters = []
    if pagination.q is not None:
        pattern = f"%{escape_like_pattern(pagination.q)}%"
        filters.append(Counter.color.ilike(pattern, escape="\\"))

    # Run one aggregate count and one LIMIT/OFFSET page query so the database
    # performs filtering and pagination instead of loading unbounded rows.
    total_items = session.scalar(select(func.count(Counter.id)).where(*filters)) or 0
    total_pages = calculate_total_pages(total_items, pagination.page_size)
    validate_page_in_range(pagination.page, total_pages)

    items: list[CounterRead] = []
    if total_items > 0:
        offset = (pagination.page - 1) * pagination.page_size
        # Order by primary key so offset pagination remains deterministic.
        rows = session.scalars(
            select(Counter)
            .where(*filters)
            .order_by(Counter.id)
            .limit(pagination.page_size)
            .offset(offset)
        )
        items = [serialize_counter(counter) for counter in rows]

    links = build_page_links(
        base_path=COUNTERS_COLLECTION_PATH,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=total_pages,
        q=pagination.q,
        extra_links={
            "create": Link(href=COUNTERS_COLLECTION_PATH, method=HttpMethod.POST)
        },
    )
    return Page[CounterRead](
        items=items,
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total_items,
        total_pages=total_pages,
        links=links,
    )


@router.get("/{counter_id}", response_model=CounterRead)
def get_counter(counter_id: int, session: DatabaseSession) -> CounterRead:
    counter = session.get(Counter, counter_id)
    if counter is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Counter not found"
        )
    return serialize_counter(counter)


@router.post("", response_model=CounterRead, status_code=status.HTTP_201_CREATED)
def create_counter(
    counter: CounterCreate,
    response: Response,
    session: DatabaseSession,
) -> CounterRead:
    created = Counter(color=counter.color)
    session.add(created)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        # Only duplicate colors reach this route under the current request
        # validation and model constraints, so expose an actionable 409 rather
        # than leaking the driver's database-specific exception.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Color is already used. Pick another color.",
        ) from None

    session.refresh(created)
    serialized = serialize_counter(created)
    response.headers["Location"] = serialized.links["self"].href
    return serialized


@router.post("/{counter_id}/increment", response_model=CounterRead)
def increment_counter(
    counter_id: int,
    increment: CounterIncrement,
    session: DatabaseSession,
) -> CounterRead:
    counter = session.get(Counter, counter_id)
    # Return 404 for stale cards or guessed IDs instead of silently creating a
    # new counter, which would make an increment request non-idempotent in scope.
    if counter is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Counter not found"
        )

    counter.value += increment.amount
    session.commit()
    session.refresh(counter)
    return serialize_counter(counter)


@router.delete("/{counter_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_counter(counter_id: int, session: DatabaseSession) -> Response:
    counter = session.get(Counter, counter_id)
    # Deletion is resource-addressed, so a missing ID is a normal 404 response
    # rather than a success that could hide client-side synchronization bugs.
    if counter is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Counter not found"
        )

    session.delete(counter)
    session.commit()
    # A successful DELETE has no representation to return; 204 also avoids
    # requiring clients to parse an artificial response body.
    return Response(status_code=status.HTTP_204_NO_CONTENT)
