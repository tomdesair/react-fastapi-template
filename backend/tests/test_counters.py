import pytest
from fastapi.testclient import TestClient

from backend.server import create_app
from backend.tests.base import MigratedDatabaseTest


class TestCounters(MigratedDatabaseTest):
    def test_default_counter_is_blue_and_can_be_incremented(self) -> None:
        # A file-backed temporary database exercises real startup persistence
        # and verifies the versioned paginated HATEOAS envelope.
        with TestClient(create_app(self.database_url)) as client:
            response = client.get("/api/v1/counters")
            assert response.status_code == 200
            assert response.json() == {
                "items": [
                    {
                        "id": 1,
                        "color": "#0000ff",
                        "value": 0,
                        "links": {
                            "self": {"href": "/api/v1/counters/1", "method": "GET"},
                            "collection": {
                                "href": "/api/v1/counters",
                                "method": "GET",
                            },
                            "increment": {
                                "href": "/api/v1/counters/1/increment",
                                "method": "POST",
                            },
                            "delete": {
                                "href": "/api/v1/counters/1",
                                "method": "DELETE",
                            },
                        },
                    }
                ],
                "page": 1,
                "pageSize": 9,
                "totalItems": 1,
                "totalPages": 1,
                "links": {
                    "self": {
                        "href": "/api/v1/counters?page=1&pageSize=9",
                        "method": "GET",
                    },
                    "create": {"href": "/api/v1/counters", "method": "POST"},
                },
            }

            increment_link = response.json()["items"][0]["links"]["increment"]
            response = client.request(
                increment_link["method"],
                increment_link["href"],
                json={"amount": 2},
            )
            assert response.status_code == 200
            assert response.json()["value"] == 2

    def test_get_counter_returns_item_or_404(self) -> None:
        with TestClient(create_app(self.database_url)) as client:
            response = client.get("/api/v1/counters/1")
            assert response.status_code == 200
            assert response.json()["color"] == "#0000ff"
            assert response.json()["links"]["self"] == {
                "href": "/api/v1/counters/1",
                "method": "GET",
            }

            missing = client.get("/api/v1/counters/999")
            assert missing.status_code == 404

    def test_counters_are_persisted_and_colors_are_unique(self) -> None:
        # Upper-case input verifies canonicalization, while restarting the app
        # with the same file proves persistence and uniqueness across processes.
        with TestClient(create_app(self.database_url)) as client:
            response = client.post("/api/v1/counters", json={"color": "#FF0000"})
            assert response.status_code == 201
            assert response.headers["Location"] == "/api/v1/counters/2"
            assert response.json()["color"] == "#ff0000"

            duplicate = client.post("/api/v1/counters", json={"color": "#ff0000"})
            assert duplicate.status_code == 409
            assert duplicate.json()["detail"] == (
                "Color is already used. Pick another color."
            )

        with TestClient(create_app(self.database_url)) as client:
            page = client.get("/api/v1/counters").json()
            assert [counter["color"] for counter in page["items"]] == [
                "#0000ff",
                "#ff0000",
            ]

    def test_counter_color_is_validated(self) -> None:
        with TestClient(create_app(self.database_url)) as client:
            response = client.post("/api/v1/counters", json={"color": "blue"})

        # Invalid formats must fail at Pydantic's boundary before reaching ORM.
        assert response.status_code == 422

    def test_collection_pagination_links_and_ordering(self) -> None:
        with TestClient(create_app(self.database_url)) as client:
            for color in ["#111111", "#222222", "#333333", "#444444"]:
                assert (
                    client.post("/api/v1/counters", json={"color": color}).status_code
                    == 201
                )

            page1 = client.get("/api/v1/counters?page=1&pageSize=2").json()
            assert [item["id"] for item in page1["items"]] == [1, 2]
            assert page1["totalItems"] == 5
            assert page1["totalPages"] == 3
            assert set(page1["links"]) == {"self", "next", "last", "create"}

            page2 = client.get(page1["links"]["next"]["href"]).json()
            assert [item["id"] for item in page2["items"]] == [3, 4]
            assert set(page2["links"]) == {
                "self",
                "first",
                "previous",
                "next",
                "last",
                "create",
            }

            page3 = client.get(page2["links"]["last"]["href"]).json()
            assert [item["id"] for item in page3["items"]] == [5]
            assert set(page3["links"]) == {"self", "first", "previous", "create"}

    def test_search_filters_and_escapes_like_wildcards(self) -> None:
        with TestClient(create_app(self.database_url)) as client:
            client.post("/api/v1/counters", json={"color": "#ff0000"})
            client.post("/api/v1/counters", json={"color": "#ff0011"})

            filtered = client.get("/api/v1/counters?page=1&pageSize=1&q=ff00").json()
            assert filtered["totalItems"] == 2
            assert filtered["totalPages"] == 2
            assert filtered["items"][0]["color"] == "#ff0000"
            assert "q=ff00" in filtered["links"]["next"]["href"]

            # Literal SQL LIKE wildcards must not match arbitrary hex colors.
            wildcard = client.get("/api/v1/counters?q=%25").json()
            assert wildcard["totalItems"] == 0
            assert wildcard["totalPages"] == 0
            assert wildcard["items"] == []

            underscore = client.get("/api/v1/counters?q=_").json()
            assert underscore["totalItems"] == 0

    @pytest.mark.parametrize(
        "query",
        [
            "page=0",
            "pageSize=0",
            "pageSize=101",
            "page=2&pageSize=9",
            f"q={'a' * 121}",
        ],
    )
    def test_invalid_or_out_of_range_pagination_returns_422(self, query: str) -> None:
        with TestClient(create_app(self.database_url)) as client:
            response = client.get(f"/api/v1/counters?{query}")

        assert response.status_code == 422

    def test_counter_can_be_deleted_and_empty_collection_rules(self) -> None:
        with TestClient(create_app(self.database_url)) as client:
            # A deliberately emptied database stays empty for this running
            # session; the default blue record is only a migration-time seed.
            response = client.delete("/api/v1/counters/1")
            assert response.status_code == 204
            assert response.content == b""

            empty = client.get("/api/v1/counters")
            assert empty.status_code == 200
            assert empty.json()["items"] == []
            assert empty.json()["totalItems"] == 0
            assert empty.json()["totalPages"] == 0
            assert set(empty.json()["links"]) == {"self", "create"}

            assert client.get("/api/v1/counters?page=2").status_code == 422
            assert client.delete("/api/v1/counters/1").status_code == 404
