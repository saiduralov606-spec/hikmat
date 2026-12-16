import io
from datetime import UTC, datetime, timedelta

from PIL import Image
from sqlalchemy import select

from app.models import AuditLog, Story
from app.models.enums import UserRole
from tests.factories import make_agent, make_group, make_user, staff_headers

# Eng kichik "MP4": ftyp sarlavhasi bilan boshlanadi (tur faylning o'zidan aniqlanadi)
MP4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 2000


def _jpeg(w=2400, h=4000) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (w, h), (200, 150, 90)).save(out, "JPEG")
    return out.getvalue()


async def _manager(session):
    u = await make_user(session, UserRole.manager)
    await session.commit()
    return staff_headers(u)


async def test_image_story_is_resized_and_listed_publicly(http, session):
    group = await make_group(session)
    h = await _manager(session)
    r = await http.post("/stories", headers=h, files={"file": ("a.jpg", _jpeg(), "image/jpeg")},
                        data={"caption": " Yangi guruh! ", "package_id": str(group.package_id), "expires_hours": "24"})
    assert r.status_code == 201, r.text
    s = r.json()
    assert s["media_type"] == "image" and s["caption"] == "Yangi guruh!" and s["expires_at"]

    pub = (await http.get("/public/stories")).json()
    assert [x["id"] for x in pub] == [s["id"]]
    assert pub[0]["package_id"] == group.package_id

    f = await http.get(f"/public/stories/files/{s['file']}")
    assert f.status_code == 200 and f.headers["content-type"] == "image/jpeg"
    with Image.open(io.BytesIO(f.content)) as img:
        assert max(img.size) == 1920

    log = (await session.execute(select(AuditLog).where(AuditLog.action == "story.create"))).scalar_one()
    assert log.entity_id == s["id"]


async def test_video_story_supports_range_requests(http, session):
    h = await _manager(session)
    r = await http.post("/stories", headers=h, files={"file": ("v.mov", MP4, "video/quicktime")},
                        data={"expires_hours": "0"})
    assert r.status_code == 201, r.text
    s = r.json()
    assert s["media_type"] == "video" and s["file"].endswith(".mp4") and s["expires_at"] is None

    part = await http.get(f"/public/stories/files/{s['file']}", headers={"Range": "bytes=0-99"})
    assert part.status_code == 206 and len(part.content) == 100
    assert part.headers["content-type"] == "video/mp4"


async def test_rejects_bad_files_and_values(http, session):
    h = await _manager(session)
    pdf = await http.post("/stories", headers=h, files={"file": ("a.pdf", b"%PDF-1.4 xxx", "application/pdf")})
    assert pdf.status_code == 400
    junk = await http.post("/stories", headers=h, files={"file": ("a.mp4", b"not a video at all", "video/mp4")})
    assert junk.status_code == 400
    bad_exp = await http.post("/stories", headers=h, files={"file": ("a.jpg", _jpeg(10, 10), "image/jpeg")},
                              data={"expires_hours": "5"})
    assert bad_exp.status_code == 400
    no_pkg = await http.post("/stories", headers=h, files={"file": ("a.jpg", _jpeg(10, 10), "image/jpeg")},
                             data={"package_id": "999"})
    assert no_pkg.status_code == 404
    assert (await http.get("/public/stories/files/abc.jpg")).status_code == 404
    assert (await session.execute(select(Story))).scalars().all() == []


async def test_hidden_and_expired_not_public_then_delete(http, session):
    h = await _manager(session)
    ids = []
    for _ in range(3):
        r = await http.post("/stories", headers=h, files={"file": ("a.jpg", _jpeg(10, 10), "image/jpeg")})
        ids.append(r.json()["id"])
    # 1-si yashiriladi, 2-sining muddati o'tadi
    assert (await http.patch(f"/stories/{ids[0]}", headers=h, json={"is_active": False})).json()["is_active"] is False
    s2 = await session.get(Story, ids[1])
    s2.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    await session.commit()

    assert [x["id"] for x in (await http.get("/public/stories")).json()] == [ids[2]]
    assert len((await http.get("/stories", headers=h)).json()) == 3  # panel hammasini ko'radi

    file = (await http.get("/stories", headers=h)).json()[0]["file"]
    assert (await http.delete(f"/stories/{ids[2]}", headers=h)).status_code == 204
    assert (await http.get(f"/public/stories/files/{file}")).status_code == 404
    assert (await http.get("/public/stories")).json() == []


async def test_only_director_and_manager(http, session):
    agent = await make_agent(session)
    cashier = await make_user(session, UserRole.cashier)
    await session.commit()
    for u in (agent, cashier):
        r = await http.post("/stories", headers=staff_headers(u), files={"file": ("a.jpg", _jpeg(10, 10), "image/jpeg")})
        assert r.status_code == 403
        assert (await http.get("/stories", headers=staff_headers(u))).status_code == 403
