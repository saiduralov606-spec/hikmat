import io
import json
import subprocess
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from PIL import Image
from sqlalchemy import select

from app.services import story_media

from app.models import AuditLog, Story
from app.models.enums import UserRole
from tests.factories import make_agent, make_group, make_user, staff_headers

needs_ffmpeg = pytest.mark.skipif(not story_media.ffmpeg_available(), reason="ffmpeg o'rnatilmagan")


def _video(w=1280, h=720, seconds=4, audio=True) -> bytes:
    """ffmpeg bilan sinov videosi (rangli test kadri + ovoz)."""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "v.mp4"
        args = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=size={w}x{h}:rate=25:duration={seconds}"]
        if audio:
            args += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}"]
        args += ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-shortest", str(out)]
        subprocess.run(args, check=True)
        return out.read_bytes()


def _probe(data: bytes) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "x.mp4"
        p.write_bytes(data)
        raw = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(p)],
                             capture_output=True, check=True).stdout
    return json.loads(raw)


def _jpeg(w=2400, h=4000) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (w, h), (200, 150, 90)).save(out, "JPEG")
    return out.getvalue()


async def _manager(session):
    u = await make_user(session, UserRole.manager)
    await session.commit()
    return staff_headers(u)


async def test_image_story_is_fitted_to_9_16_and_listed_publicly(http, session):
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
        assert img.size == story_media.IMAGE_SIZE

    log = (await session.execute(select(AuditLog).where(AuditLog.action == "story.create"))).scalar_one()
    assert log.entity_id == s["id"]


def test_image_cover_crop_follows_focus():
    # Chap yarmi qizil, o'ng yarmi ko'k yotiq rasm: fokus o'ngda bo'lsa natija ko'k
    img = Image.new("RGB", (2000, 1000), (220, 20, 20))
    img.paste((20, 20, 220), (1000, 0, 2000, 1000))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    for fx, expect_blue in ((0.0, False), (1.0, True)):
        out = story_media.process_image(buf.getvalue(), story_media.Edit(fit="cover", focus_x=fx))
        with Image.open(io.BytesIO(out)) as res:
            assert res.size == story_media.IMAGE_SIZE
            r, _, b = res.getpixel((540, 960))
            assert (b > r) is expect_blue


@needs_ffmpeg
async def test_video_is_reencoded_trimmed_and_served_with_range(http, session):
    h = await _manager(session)
    r = await http.post("/stories", headers=h, files={"file": ("v.mov", _video(), "video/quicktime")},
                        data={"expires_hours": "0", "fit": "cover", "zoom": "1.5", "focus_x": "0.2",
                              "trim_start": "1", "trim_end": "3"})
    assert r.status_code == 201, r.text
    s = r.json()
    assert s["media_type"] == "video" and s["file"].endswith(".mp4") and s["expires_at"] is None

    f = await http.get(f"/public/stories/files/{s['file']}")
    info = _probe(f.content)
    v = next(x for x in info["streams"] if x["codec_type"] == "video")
    assert (v["codec_name"], v["width"], v["height"]) == ("h264", 720, 1280)
    assert any(x["codec_type"] == "audio" for x in info["streams"])
    assert 1.8 <= float(info["format"]["duration"]) <= 2.3  # 1–3 soniya kesib olindi

    part = await http.get(f"/public/stories/files/{s['file']}", headers={"Range": "bytes=0-99"})
    assert part.status_code == 206 and len(part.content) == 100
    assert part.headers["content-type"] == "video/mp4"


@needs_ffmpeg
async def test_video_contain_and_mute(http, session):
    h = await _manager(session)
    r = await http.post("/stories", headers=h, files={"file": ("v.mp4", _video(640, 360, 2), "video/mp4")},
                        data={"fit": "contain", "mute": "true"})
    assert r.status_code == 201, r.text
    info = _probe((await http.get(f"/public/stories/files/{r.json()['file']}")).content)
    v = next(x for x in info["streams"] if x["codec_type"] == "video")
    assert (v["width"], v["height"]) == (720, 1280)
    assert not any(x["codec_type"] == "audio" for x in info["streams"])


async def test_rejects_bad_files_and_values(http, session):
    h = await _manager(session)
    pdf = await http.post("/stories", headers=h, files={"file": ("a.pdf", b"%PDF-1.4 xxx", "application/pdf")})
    assert pdf.status_code == 400
    junk = await http.post("/stories", headers=h, files={"file": ("a.mp4", b"not a video at all", "video/mp4")})
    assert junk.status_code == 400
    if story_media.ffmpeg_available():  # ftyp sarlavhasi bor, lekin ichi buzilgan
        broken = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 2000
        r = await http.post("/stories", headers=h, files={"file": ("b.mp4", broken, "video/mp4")})
        assert r.status_code == 400 and "Videoni" in r.json()["detail"]
    bad_zoom = await http.post("/stories", headers=h, files={"file": ("a.jpg", _jpeg(10, 10), "image/jpeg")},
                               data={"fit": "cover", "zoom": "5"})
    assert bad_zoom.status_code == 400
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


# ---------- Like va izohlar ----------
from tests.conftest import TEST_BOT_TOKEN  # noqa: E402
from tests.factories import make_client, make_init_data  # noqa: E402


def _tg(user_id: int) -> dict:
    return {"X-Telegram-Init-Data": make_init_data(TEST_BOT_TOKEN, user_id)}


async def _story(http, h) -> int:
    r = await http.post("/stories", headers=h, files={"file": ("a.jpg", _jpeg(10, 10), "image/jpeg")})
    return r.json()["id"]


async def test_like_toggle_is_idempotent_and_shown_to_viewer(http, session):
    h = await _manager(session)
    sid = await _story(http, h)

    for _ in range(2):  # ikki marta bosilsa ham bitta like
        r = await http.put(f"/public/stories/{sid}/like", headers=_tg(111), json={"liked": True})
        assert r.status_code == 200 and r.json() == {"liked": True}
    await http.put(f"/public/stories/{sid}/like", headers=_tg(222), json={"liked": True})

    mine = (await http.get("/public/stories", headers=_tg(111))).json()
    assert mine[0]["liked"] is True
    anon = (await http.get("/public/stories")).json()
    assert anon[0]["liked"] is False

    listed = (await http.get("/stories", headers=h)).json()
    assert listed[0]["likes_count"] == 2

    await http.put(f"/public/stories/{sid}/like", headers=_tg(111), json={"liked": False})
    assert (await http.get("/public/stories", headers=_tg(111))).json()[0]["liked"] is False
    likes = (await http.get(f"/stories/likes?story_id={sid}", headers=h)).json()
    assert [x["telegram_id"] for x in likes] == [222]


async def test_comment_goes_to_panel_with_client_info(http, session):
    h = await _manager(session)
    client = await make_client(session, telegram_id=555)
    await session.commit()
    sid = await _story(http, h)

    r = await http.post(f"/public/stories/{sid}/comments", headers=_tg(555), json={"text": "  Narxi qancha?  "})
    assert r.status_code == 201, r.text
    await http.post(f"/public/stories/{sid}/comments", headers=_tg(777), json={"text": "Zo'r!"})

    comments = (await http.get("/stories/comments", headers=h)).json()
    assert [c["text"] for c in comments] == ["Zo'r!", "Narxi qancha?"]
    known = comments[1]
    assert known["client_id"] == client.id and known["client_phone"] == client.phone
    assert known["author_name"] == "Karim" and known["story_file"].endswith(".jpg")
    assert comments[0]["client_id"] is None  # ro'yxatdan o'tmagan ham yoza oladi

    assert (await http.get("/stories", headers=h)).json()[0]["comments_count"] == 2
    # Izohlar boshqa mijozlarga ko'rinmaydi
    assert "text" not in (await http.get("/public/stories")).json()[0]

    assert (await http.delete(f"/stories/comments/{known['id']}", headers=h)).status_code == 204
    assert len((await http.get("/stories/comments", headers=h)).json()) == 1


async def test_reactions_require_valid_telegram_and_visible_story(http, session):
    h = await _manager(session)
    sid = await _story(http, h)
    bad = {"X-Telegram-Init-Data": make_init_data("999:WRONG", 111)}
    assert (await http.put(f"/public/stories/{sid}/like", headers=bad, json={"liked": True})).status_code == 401
    assert (await http.post(f"/public/stories/{sid}/comments", json={"text": "salom"})).status_code == 401
    assert (await http.post(f"/public/stories/{sid}/comments", headers=_tg(1), json={"text": " "})).status_code == 400
    # Yashirilgan istoriyaga like/izoh yo'q
    await http.patch(f"/stories/{sid}", headers=h, json={"is_active": False})
    assert (await http.put(f"/public/stories/{sid}/like", headers=_tg(1), json={"liked": True})).status_code == 404


async def test_comment_rate_limit(http, session):
    h = await _manager(session)
    sid = await _story(http, h)
    codes = [(await http.post(f"/public/stories/{sid}/comments", headers=_tg(42), json={"text": f"izoh {i}"})).status_code
             for i in range(11)]
    assert codes[:10] == [201] * 10 and codes[10] == 429


async def test_reaction_lists_only_for_managers(http, session):
    cashier = await make_user(session, UserRole.cashier)
    await session.commit()
    for path in ("/stories/comments", "/stories/likes"):
        assert (await http.get(path, headers=staff_headers(cashier))).status_code == 403
