import pytest
from fastapi.testclient import TestClient

from app.auth import current_user
from app.core.tenancy import InMemoryShopStore, MemoryDatabase, get_shop_store
from app.main import app


@pytest.fixture()
def mem_db():
    return MemoryDatabase(persist_path=None)


@pytest.fixture()
def make_client(mem_db):
    def _build(uid: str = "shop-a"):
        def _fake_user():
            return {"uid": uid, "email": f"{uid}@kiranaos.test"}

        def _fake_store():
            return InMemoryShopStore(mem_db, uid)

        app.dependency_overrides[current_user] = _fake_user
        app.dependency_overrides[get_shop_store] = _fake_store
        return TestClient(app)

    yield _build
    app.dependency_overrides.clear()
