import base64
import io

import pytest
from PIL import Image

from prajna.store import Store
from prajna.validation import MAX_BYTES, Invalid, inspect_file


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "test.sqlite3")


def upload(name="table.csv", content=b"key,value\n1,x", **options):
    return dict(
        action="upload",
        name="Demo",
        file=name,
        content=base64.b64encode(content).decode(),
        **options,
    )


def test_persistence(store):
    key = store.execute(upload())
    reopened = Store(store.path)
    snap = reopened.snapshot()
    assert snap["projects"][0]["id"] == key == snap["datasets"][0]["project"]
    assert snap["datasets"][0]["info"] == {"rows": 1, "columns": 2}
    assert "content" not in snap["datasets"][0]
    with reopened.connection() as db:
        assert (
            db.execute("SELECT content FROM datasets").fetchone()[0]
            == b"key,value\n1,x"
        )


def test_scoped_duplicates_and_cascade(store):
    first = store.execute(upload())
    second = store.execute({"action": "create", "name": "Second"})
    with pytest.raises(Invalid, match="already exists"):
        store.execute(upload("renamed.csv", id=first))
    store.execute(upload(id=second))
    store.execute({"action": "deleteProject", "id": first})
    assert [d["project"] for d in store.snapshot()["datasets"]] == [second]
    with pytest.raises(Invalid):
        store.execute(upload(id=first))


def test_project_constraints(store):
    store.execute({"action": "create", "name": "  Test "})
    for name in ["test", "", "x" * 81, "\x00", None, 42]:
        with pytest.raises(Invalid):
            store.execute({"action": "create", "name": name})
    assert [p["name"] for p in store.snapshot()["projects"]] == ["Test"]


@pytest.mark.parametrize(
    "name,raw",
    [
        ("../x.csv", b"a\n1"),
        ("x\\y.txt", b"abc"),
        ("test.exe", b"ab"),
        ("x.txt", b""),
        ("x.txt", b"\x00"),
        ("x.txt", b"\xff"),
        ("x.txt", b"a" * (MAX_BYTES + 1)),
        ("x.csv", b"a,b"),
        ("x.csv", b"a\n1\n" * 25001),
        ("x.csv", b"a,a\n1,2"),
        ("x.csv", b"a,b\n1"),
        ("x.csv", b'a\n"bad'),
        ("x.json", b'{"a":NaN}'),
        ("x.json", b'{"a":1,"a":2}'),
        ("x.json", b"[]"),
        ("x.json", b'[{"a":[]}]'),
        ("x.json", b"42"),
        ("x.json", b"{"),
        ("x.png", b"broken"),
        ("x.jpg", b"broken"),
    ],
    ids=lambda v: f"{len(v)}bytes" if isinstance(v, bytes) else v,
)
def test_invalid_import_atomic(store, name, raw):
    with pytest.raises(Invalid):
        store.execute(upload(name, raw))
    assert not store.snapshot()["projects"]
    assert not store.snapshot()["datasets"]


@pytest.mark.parametrize("fmt", ["JPEG", "PNG"])
def test_image(fmt):
    buffer = io.BytesIO()
    Image.new("RGB", (32, 20)).save(buffer, format=fmt)
    raw = buffer.getvalue()
    assert inspect_file("file." + fmt, raw)[2] == {"width": 32, "height": 20}
    with pytest.raises(Invalid):
        inspect_file("file." + fmt, raw[: len(raw) // 2])
    with pytest.raises(Invalid):
        inspect_file("file." + ("jpg" if fmt == "PNG" else "png"), raw)


def test_text_formats():
    assert inspect_file("x.JSON", b'[{"a": 2},{"b":null}]')[2] == {
        "rows": 2,
        "columns": 2,
    }
    assert inspect_file("x.txt", "प्रज्ञा".encode())[2] == {"characters": len("प्रज्ञा")}
    assert (
        inspect_file("x.csv", b'\xef\xbb\xbfkey,value\n"one, two","a\nb"')[2]["rows"]
        == 1
    )


def test_corrupt_payload(store):
    with pytest.raises(Invalid):
        store.execute({"action": "upload", "content": "not base64"})
