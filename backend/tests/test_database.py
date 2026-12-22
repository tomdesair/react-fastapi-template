from fastapi.testclient import TestClient


def test_database_migration_creates_schema_and_seeds_default(
    client: TestClient,
) -> None:
    page = client.get("/api/v1/counters").json()
    assert [
        {
            "id": item["id"],
            "color": item["color"],
            "value": item["value"],
        }
        for item in page["items"]
    ] == [{"id": 1, "color": "#0000ff", "value": 0}]
