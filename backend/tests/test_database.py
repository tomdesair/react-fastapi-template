from fastapi.testclient import TestClient

from backend.server import create_app
from backend.tests.base import MigratedDatabaseTest


class TestDatabaseMigration(MigratedDatabaseTest):
    def test_database_migration_creates_schema_and_seeds_default(self) -> None:
        with TestClient(create_app(self.database_url)) as client:
            page = client.get("/api/v1/counters").json()
            assert [
                {
                    "id": item["id"],
                    "color": item["color"],
                    "value": item["value"],
                }
                for item in page["items"]
            ] == [{"id": 1, "color": "#0000ff", "value": 0}]
