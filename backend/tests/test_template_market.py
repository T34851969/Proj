"""Template market: seeding, public listing/filtering, usage counter, admin CRUD & gating."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.services import template_market_store as store
from app.services.template_seeds import SCHEMA_SEEDS

BUILTIN_IDS = ["202501", "202502", "202503", "202504"]
SCHEMA_IDS = [item["id"] for item in SCHEMA_SEEDS]
LEGACY_FIELDS = {"id", "name", "description", "folderPath", "thumbnail", "author", "link"}
CLIENT_BUNDLED = Path(__file__).resolve().parents[2] / "client" / "public" / "templates.json"

VALID_SCHEMA = copy.deepcopy(SCHEMA_SEEDS[0]["schemaConfig"])


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def admin(monkeypatch):
    monkeypatch.setattr(settings, "admin_username", "rootadm01")
    monkeypatch.setattr(settings, "admin_password", "adminpass99")
    with TestClient(app) as c:
        r = c.post("/api/auth/login", json={"username": "rootadm01", "password": "adminpass99"})
        assert r.status_code == 200, r.text
        c.headers.update(_auth(r.json()["token"]))
        yield c


def _new_schema_template(c: TestClient, **overrides) -> dict:
    body = {
        "name": "测试云端模板",
        "description": "pytest",
        "category": "tech",
        "tags": ["测试"],
        "renderMode": "schema",
        "schemaConfig": copy.deepcopy(VALID_SCHEMA),
        "status": "published",
        "sortOrder": 5,
        **overrides,
    }
    r = c.post("/api/admin/templates", json=body)
    assert r.status_code == 201, r.text
    return r.json()


# ---------------------------------------------------------------------------
# 种子初始化
# ---------------------------------------------------------------------------

class TestSeeding:
    def test_seeds_builtin_and_schema_templates(self, client):
        items = client.get("/api/templates").json()
        ids = [t["id"] for t in items]
        assert ids[:4] == BUILTIN_IDS  # 默认排序:内置在前,ID 冻结
        assert set(SCHEMA_IDS) <= set(ids)
        assert len({t["name"] for t in items}) == len(items), "模板名不得重名"

        by_id = {t["id"]: t for t in items}
        for tid, folder in zip(BUILTIN_IDS, ["templateA", "templateB", "templateC", "templateD"]):
            assert by_id[tid]["renderMode"] == "builtin"
            assert by_id[tid]["folderPath"] == folder
            assert by_id[tid]["schemaConfig"] is None
        layouts = {by_id[tid]["schemaConfig"]["layout"] for tid in SCHEMA_IDS}
        assert layouts == {"single-column", "two-column", "banner-header"}
        for tid in SCHEMA_IDS:
            assert by_id[tid]["renderMode"] == "schema"
            assert by_id[tid]["layout"] == by_id[tid]["schemaConfig"]["layout"]

    def test_response_keeps_legacy_fields(self, client):
        for item in client.get("/api/templates").json():
            assert LEGACY_FIELDS <= set(item)

    def test_seed_runs_once(self, admin):
        _new_schema_template(admin)
        store.init_db()  # 二次启动不应重复导入或覆盖
        assert len(admin.get("/api/admin/templates").json()) == len(BUILTIN_IDS) + len(SCHEMA_IDS) + 1
        assert settings.templates_db_path.exists()

    def test_legacy_templates_json_is_respected(self, isolate_data_dir):
        legacy = [
            {"id": "202501", "name": "x", "folderPath": "templateA"},
            {"id": "202503", "name": "x", "folderPath": "templateC"},
            {"id": "custom01", "name": "运营自加双栏", "folderPath": "templateX", "thumbnail": "preview.jpg"},
        ]
        (isolate_data_dir / "templates.json").write_text(json.dumps(legacy), encoding="utf-8")
        store.init_db()
        everything = {t["id"]: t for t in store.list_templates(include_unpublished=True)}
        assert everything["202502"]["status"] == "archived"  # 运营曾下线的保持不可见
        assert everything["202501"]["status"] == "published"
        assert everything["custom01"]["renderMode"] == "builtin"
        assert everything["custom01"]["layout"] == "two-column"
        public_ids = [t["id"] for t in store.list_templates()]
        assert "202502" not in public_ids and "custom01" in public_ids

    def test_client_bundled_list_matches_seeds(self):
        """client/public/templates.json 是离线兜底,必须与服务端种子一致。"""
        if not CLIENT_BUNDLED.exists():
            pytest.skip("client 目录不在本检出中")
        bundled = {t["id"]: t for t in json.loads(CLIENT_BUNDLED.read_text(encoding="utf-8"))}
        store.init_db()
        seeded = {t["id"]: t for t in store.list_templates()}
        assert set(bundled) == set(seeded)
        for tid, item in seeded.items():
            for key in ("name", "category", "layout", "renderMode", "folderPath", "schemaConfig", "tags"):
                assert bundled[tid].get(key) == item[key], f"{tid}.{key} 与种子不一致"


# ---------------------------------------------------------------------------
# 公开列表:筛选 / 搜索 / 排序 / 匿名访问
# ---------------------------------------------------------------------------

class TestPublicListing:
    def test_filters(self, client):
        tech = client.get("/api/templates", params={"category": "tech"}).json()
        assert tech and all(t["category"] == "tech" for t in tech)
        two = client.get("/api/templates", params={"layout": "two-column"}).json()
        assert {t["id"] for t in two} == {"202503", "202602"}
        hits = client.get("/api/templates", params={"q": "墨绿"}).json()
        assert [t["id"] for t in hits] == ["202602"]
        by_tag = client.get("/api/templates", params={"q": "云端"}).json()
        assert {t["id"] for t in by_tag} == set(SCHEMA_IDS)

    def test_invalid_filter_rejected(self, client):
        assert client.get("/api/templates", params={"category": "bogus"}).status_code == 422
        assert client.get("/api/templates", params={"sort": "random"}).status_code == 422

    def test_popular_sort(self, client):
        client.post("/api/templates/202603/use")
        first = client.get("/api/templates", params={"sort": "popular"}).json()[0]
        assert first["id"] == "202603"

    def test_only_published_visible(self, admin):
        draft = _new_schema_template(admin, status="draft")
        public_ids = {t["id"] for t in admin.get("/api/templates").json()}
        assert draft["id"] not in public_ids
        admin_ids = {t["id"] for t in admin.get("/api/admin/templates").json()}
        assert draft["id"] in admin_ids

    def test_public_endpoints_open_in_required_mode(self, client, monkeypatch):
        monkeypatch.setattr(settings, "auth_mode", "required")
        assert client.get("/api/templates").status_code == 200
        assert client.post("/api/templates/202501/use").status_code == 200
        # 其余接口仍受保护
        assert client.get("/api/prompt-templates").status_code == 401
        assert client.get("/api/admin/templates").status_code == 401


# ---------------------------------------------------------------------------
# 使用计数
# ---------------------------------------------------------------------------

class TestUsageCounter:
    def test_increment_and_dedup(self, client):
        r = client.post("/api/templates/202501/use")
        assert r.status_code == 200
        assert r.json() == {"id": "202501", "usageCount": 1, "counted": True}
        # 同一调用方短时间重复上报不重复计数
        again = client.post("/api/templates/202501/use").json()
        assert again["usageCount"] == 1 and again["counted"] is False
        listed = {t["id"]: t for t in client.get("/api/templates").json()}
        assert listed["202501"]["usageCount"] == 1

    def test_per_minute_cap(self, admin):
        ids = [_new_schema_template(admin, name=f"批量{i}")["id"] for i in range(3)]
        from app.routes.templates import UsageGuard

        UsageGuard.PER_MINUTE, original = 2, UsageGuard.PER_MINUTE
        try:
            results = [admin.post(f"/api/templates/{tid}/use").json()["counted"] for tid in ids]
        finally:
            UsageGuard.PER_MINUTE = original
        assert results == [True, True, False]

    def test_unknown_or_unpublished(self, admin):
        assert admin.post("/api/templates/nope/use").status_code == 404
        draft = _new_schema_template(admin, status="draft")
        assert admin.post(f"/api/templates/{draft['id']}/use").status_code == 404


# ---------------------------------------------------------------------------
# 运营 CRUD
# ---------------------------------------------------------------------------

class TestAdminCrud:
    def test_create_schema_template_visible_immediately(self, admin):
        created = _new_schema_template(admin)
        assert created["id"].startswith("tpl-")
        assert created["renderMode"] == "schema" and created["folderPath"] == ""
        assert created["layout"] == VALID_SCHEMA["layout"]
        # 省略的嵌套字段由服务端补齐默认值
        assert created["schemaConfig"]["header"]["style"] in {"left", "center", "banner"}
        public = {t["id"]: t for t in admin.get("/api/templates").json()}
        assert public[created["id"]]["schemaConfig"] == created["schemaConfig"]
        events = admin.get("/api/admin/events", params={"type": "template_create"}).json()
        assert events and created["id"] in events[0]["detail"]

    def test_schema_defaults_filled(self, admin):
        minimal = {"layout": "banner-header", "palette": {"primary": "#112233", "secondary": "#445566"}}
        created = _new_schema_template(admin, schemaConfig=minimal)
        cfg = created["schemaConfig"]
        assert cfg["version"] == 1 and cfg["palette"]["background"] == "#ffffff"
        assert cfg["typography"]["fontFamily"] == "sans"
        assert created["layout"] == "banner-header"

    def test_update_status_sort_and_schema(self, admin):
        created = _new_schema_template(admin)
        tid = created["id"]
        new_schema = copy.deepcopy(VALID_SCHEMA)
        new_schema["layout"] = "two-column"
        new_schema["sectionTitle"]["style"] = "pill"
        r = admin.put(
            f"/api/admin/templates/{tid}",
            json={"status": "archived", "sortOrder": 1, "schemaConfig": new_schema, "tags": ["a", "a", " b "]},
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["status"] == "archived" and body["sortOrder"] == 1
        assert body["layout"] == "two-column"
        assert body["schemaConfig"]["sectionTitle"]["style"] == "pill"
        assert body["tags"] == ["a", "b"]
        assert tid not in {t["id"] for t in admin.get("/api/templates").json()}

    def test_builtin_can_be_unpublished_but_not_deleted(self, admin):
        r = admin.put("/api/admin/templates/202502", json={"status": "draft", "name": "清爽单栏 V2"})
        assert r.status_code == 200
        assert r.json()["folderPath"] == "templateB"  # 内置组件指向不可变
        assert "202502" not in {t["id"] for t in admin.get("/api/templates").json()}
        r = admin.delete("/api/admin/templates/202502")
        assert r.status_code == 400
        assert "不可删除" in r.json()["detail"]
        assert admin.put("/api/admin/templates/202502", json={"schemaConfig": VALID_SCHEMA}).status_code == 400

    def test_delete_schema_template(self, admin):
        created = _new_schema_template(admin)
        assert admin.delete(f"/api/admin/templates/{created['id']}").json() == {"ok": True}
        assert admin.delete(f"/api/admin/templates/{created['id']}").status_code == 404
        assert admin.put(f"/api/admin/templates/{created['id']}", json={"name": "x"}).status_code == 404

    def test_create_builtin_requires_folder(self, admin):
        r = admin.post("/api/admin/templates", json={"name": "x", "renderMode": "builtin"})
        assert r.status_code == 400
        r = admin.post(
            "/api/admin/templates",
            json={"name": "x", "renderMode": "builtin", "folderPath": "../etc"},
        )
        assert r.status_code == 422


# ---------------------------------------------------------------------------
# Schema 合法性 / 大小上限 / 字段消毒
# ---------------------------------------------------------------------------

class TestSchemaValidation:
    @pytest.mark.parametrize(
        "mutate",
        [
            lambda s: s.update(layout="three-column"),
            lambda s: s["palette"].update(primary="red"),
            lambda s: s["palette"].update(primary="#12345g"),
            lambda s: s.update(evil="<script>"),
            lambda s: s["sectionTitle"].update(style="neon"),
            lambda s: s["typography"].update(fontSize=40),
            lambda s: s["columns"].update(sidebarSections=["skills", "skills"]),
            lambda s: s["columns"].update(sidebarSections=["unknown"]),
            lambda s: s.update(version=2),
            lambda s: s.pop("palette"),
        ],
    )
    def test_invalid_schema_rejected(self, admin, mutate):
        schema = copy.deepcopy(VALID_SCHEMA)
        mutate(schema)
        r = admin.post(
            "/api/admin/templates",
            json={"name": "坏模板", "renderMode": "schema", "schemaConfig": schema},
        )
        assert r.status_code == 400, r.text
        assert "schemaConfig" in r.json()["detail"]

    def test_schema_required_for_schema_mode(self, admin):
        r = admin.post("/api/admin/templates", json={"name": "无配置", "renderMode": "schema"})
        assert r.status_code == 400

    def test_schema_size_limit(self, admin, monkeypatch):
        monkeypatch.setattr(store, "MAX_SCHEMA_JSON_BYTES", 200)
        r = admin.post(
            "/api/admin/templates",
            json={"name": "超大", "renderMode": "schema", "schemaConfig": VALID_SCHEMA},
        )
        assert r.status_code == 400 and "16KB" in r.json()["detail"]

    @pytest.mark.parametrize(
        "field,value",
        [
            ("thumbnail", "javascript:alert(1)"),
            ("thumbnail", "data:text/html;base64,PHNjcmlwdD4="),
            ("thumbnail", "../../secret.png"),
            ("link", "javascript:alert(1)"),
        ],
    )
    def test_unsafe_urls_rejected(self, admin, field, value):
        r = admin.post(
            "/api/admin/templates",
            json={"name": "x", "renderMode": "schema", "schemaConfig": VALID_SCHEMA, field: value},
        )
        assert r.status_code == 400, r.text

    def test_safe_thumbnail_accepted(self, admin):
        created = _new_schema_template(admin, thumbnail="data:image/png;base64,iVBORw0KGgo=", link="https://example.com")
        assert created["thumbnail"].startswith("data:image/png")

    def test_update_layout_must_go_through_schema(self, admin):
        created = _new_schema_template(admin)
        r = admin.put(f"/api/admin/templates/{created['id']}", json={"layout": "banner-header"})
        assert r.status_code == 400


# ---------------------------------------------------------------------------
# 越权:401 / 403(AUTH_MODE=optional 也不能绕过)
# ---------------------------------------------------------------------------

class TestGating:
    @pytest.mark.parametrize("auth_mode", ["optional", "required"])
    def test_anonymous_gets_401(self, client, monkeypatch, auth_mode):
        monkeypatch.setattr(settings, "auth_mode", auth_mode)
        assert client.get("/api/admin/templates").status_code == 401
        assert client.post("/api/admin/templates", json={"name": "x"}).status_code == 401
        assert client.put("/api/admin/templates/202601", json={"name": "x"}).status_code == 401
        assert client.delete("/api/admin/templates/202601").status_code == 401

    def test_normal_user_gets_403(self, client):
        r = client.post("/api/auth/register", json={"username": "student01", "password": "passw0rd123"})
        token = r.json()["token"]
        h = _auth(token)
        assert client.get("/api/admin/templates", headers=h).status_code == 403
        body = {"name": "x", "renderMode": "schema", "schemaConfig": VALID_SCHEMA}
        assert client.post("/api/admin/templates", json=body, headers=h).status_code == 403
        assert client.put("/api/admin/templates/202601", json={"status": "draft"}, headers=h).status_code == 403
        assert client.delete("/api/admin/templates/202601", headers=h).status_code == 403
        assert "202601" in {t["id"] for t in client.get("/api/templates").json()}
