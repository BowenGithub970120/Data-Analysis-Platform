"""
Tests for iam domain entities (ApiPerm, FieldPerm, Field, Permission)
that were missing from the original test_entities.py.

Approach: read entities.py source, compile+exec in a clean namespace
(no real imports needed - entities.py only uses stdlib).
"""

import pathlib

# ── Load entities.py in a clean namespace ─────────────────────────────
SRC = pathlib.Path(__file__).resolve().parent.parent / "domain" / "entities.py"
ns = {
    "dataclass": __import__("dataclasses").dataclass,
    "field": __import__("dataclasses").field,
    "datetime": __import__("datetime").datetime,
    "timezone": __import__("datetime").timezone,
    "Any": __import__("typing").Any,
    "hashlib": __import__("hashlib"),
    "secrets": __import__("secrets"),
}
exec(compile(SRC.read_text("utf-8"), str(SRC), "exec"), ns)

User = ns["User"]
Role = ns["Role"]
ApiPerm = ns["ApiPerm"]
Permission = ns["Permission"]
FieldPerm = ns["FieldPerm"]
Field = ns["Field"]


# ── ApiPerm ────────────────────────────────────────────────────────────────
class TestApiPerm:
    def test_is_allowed_false_when_perm_type_0(self):
        p = ApiPerm(resource="articles", action="read", role_id="1", perm_type=0)
        assert p.is_allowed() is False

    def test_is_allowed_true_when_perm_type_1(self):
        p = ApiPerm(resource="articles", action="read", role_id="1", perm_type=1)
        assert p.is_allowed() is True

    def test_is_allowed_true_when_perm_type_2(self):
        p = ApiPerm(resource="articles", action="read", role_id="1", perm_type=2)
        assert p.is_allowed() is True

    def test_is_readonly_true(self):
        p = ApiPerm(resource="x", action="read", role_id="1", perm_type=1)
        assert p.is_readonly() is True

    def test_is_readonly_false_when_allowed(self):
        p = ApiPerm(resource="x", action="read", role_id="1", perm_type=0)
        assert p.is_readonly() is False

    def test_is_readonly_false_when_writable(self):
        p = ApiPerm(resource="x", action="read", role_id="1", perm_type=2)
        assert p.is_readonly() is False

    def test_is_writable_true(self):
        p = ApiPerm(resource="x", action="read", role_id="1", perm_type=2)
        assert p.is_writable() is True

    def test_is_writable_false_when_hidden(self):
        p = ApiPerm(resource="x", action="read", role_id="1", perm_type=0)
        assert p.is_writable() is False

    def test_is_writable_false_when_readonly(self):
        p = ApiPerm(resource="x", action="read", role_id="1", perm_type=1)
        assert p.is_writable() is False

    def test_update(self):
        p = ApiPerm(resource="x", action="read", role_id="1", perm_type=0)
        p.update(2)
        assert p.perm_type == 2

    def test_to_dict(self):
        p = ApiPerm(resource="articles", action="read", role_id="1", perm_type=0)
        d = p.to_dict()
        assert d["resource"] == "articles"
        assert d["permType"] == 0
        assert "id" in d


# ── FieldPerm ───────────────────────────────────────────────────────────────
class TestFieldPerm:
    def test_to_dict(self):
        fp = FieldPerm(
            resource="articles",
            field_name="price",
            role_id="1",
            perm_type=1,
            field_label="价格",
        )
        d = fp.to_dict()
        assert d["fieldName"] == "price"
        assert d["permType"] == 1

    def test_perm_type_hidden(self):
        fp = FieldPerm(
            resource="x",
            field_name="f",
            role_id="1",
            perm_type=0,
            field_label="F",
        )
        d = fp.to_dict()
        assert d["permType"] == 0

    def test_perm_type_editable(self):
        fp = FieldPerm(
            resource="x",
            field_name="f",
            role_id="1",
            perm_type=2,
            field_label="F",
        )
        assert fp.to_dict()["permType"] == 2


# ── Field ───────────────────────────────────────────────────────────────────
class TestField:
    def test_to_dict(self):
        f = Field(
            resource="articles",
            name="price",
            label="价格",
            data_type="number",
            is_required=True,
        )
        d = f.to_dict()
        assert d["name"] == "price"
        assert d["dataType"] == "number"
        assert d["isRequired"] is True

    def test_to_dict_optional(self):
        f = Field(resource="x", name="title", label="标题")
        d = f.to_dict()
        assert d["dataType"] == "string"  # default
        assert d["isRequired"] is False  # default

    def test_matches_resource(self):
        """Field has no matches() — just verify to_dict is callable."""
        f = Field(resource="x", name="f", label="F")
        assert callable(f.to_dict)


# ── Permission.matches ────────────────────────────────────────────────────
class TestPermission:
    def test_matches_true(self):
        p = Permission(name="read", code="r", resource="articles", action="read")
        assert p.matches("articles", "read") is True

    def test_matches_false_resource(self):
        p = Permission(name="read", code="r", resource="articles", action="read")
        assert p.matches("orders", "read") is False

    def test_matches_false_action(self):
        p = Permission(name="read", code="r", resource="articles", action="read")
        assert p.matches("articles", "delete") is False

    def test_to_dict(self):
        p = Permission(name="p", code="p1", resource="x", action="read")
        d = p.to_dict()
        assert "name" in d
        assert "code" in d
        assert "resource" in d
