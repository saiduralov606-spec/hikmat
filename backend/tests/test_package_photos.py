import io

from PIL import Image

from app.models.enums import UserRole
from app.services import package_photos
from tests.factories import make_agent, make_group, make_user, staff_headers


def _jpeg_with_gps(w=3000, h=2000) -> bytes:
    img = Image.new("RGB", (w, h), (120, 160, 90))
    exif = Image.Exif()
    exif[0x8825] = {1: "N", 2: (41.0, 18.0, 0.0)}  # GPS — saqlangan faylda qolmasligi kerak
    exif[0x0110] = "Telefon modeli"
    out = io.BytesIO()
    img.save(out, "JPEG", exif=exif)
    return out.getvalue()


async def _package(session):
    group = await make_group(session)
    manager = await make_user(session, UserRole.manager)
    await session.commit()
    return group.package_id, manager


async def test_upload_resizes_strips_exif_and_serves_publicly(http, session):
    pid, manager = await _package(session)
    h = staff_headers(manager)
    r = await http.post(f"/packages/{pid}/photos", headers=h,
                        files={"file": ("makka.jpg", _jpeg_with_gps(), "image/jpeg")})
    assert r.status_code == 201, r.text
    [name] = r.json()["photos"]

    pub = await http.get(f"/public/photos/{name}")
    assert pub.status_code == 200
    assert pub.headers["content-type"] == "image/jpeg"
    assert "immutable" in pub.headers["cache-control"]
    with Image.open(io.BytesIO(pub.content)) as img:
        assert max(img.size) == package_photos.MAX_SIDE
        assert not img.getexif()  # GPS va telefon modeli olib tashlangan

    # Mini App katalogida ham ko'rinadi
    cat = (await http.get(f"/public/packages/{pid}")).json()
    assert cat["photos"] == [name]


async def test_cover_order_and_delete(http, session):
    pid, manager = await _package(session)
    h = staff_headers(manager)
    names = []
    for color in ((10, 10, 10), (200, 200, 200)):
        buf = io.BytesIO()
        Image.new("RGBA", (400, 300), (*color, 128)).save(buf, "PNG")  # shaffof PNG ham qabul qilinadi
        r = await http.post(f"/packages/{pid}/photos", headers=h, files={"file": ("a.png", buf.getvalue(), "image/png")})
        assert r.status_code == 201, r.text
        names = r.json()["photos"]
    first, second = names

    r = await http.post(f"/packages/{pid}/photos/{second}/cover", headers=h)
    assert r.json()["photos"] == [second, first]

    r = await http.delete(f"/packages/{pid}/photos/{second}", headers=h)
    assert r.json()["photos"] == [first]
    assert (await http.get(f"/public/photos/{second}")).status_code == 404
    assert not package_photos.path_of(second).exists()


async def test_rejects_non_images_and_bad_names(http, session):
    pid, manager = await _package(session)
    h = staff_headers(manager)
    r = await http.post(f"/packages/{pid}/photos", headers=h,
                        files={"file": ("x.pdf", b"%PDF-1.4 hujjat", "application/pdf")})
    assert r.status_code == 400
    r = await http.post(f"/packages/{pid}/photos", headers=h,
                        files={"file": ("x.jpg", b"\xff\xd8\xff buzilgan", "image/jpeg")})
    assert r.status_code == 400
    # Boshqa faylga yo'l ochilmaydi
    assert (await http.get("/public/photos/..%2F..%2Fconfig.py")).status_code == 404
    assert (await http.get("/public/photos/abc.jpg")).status_code == 404


async def test_only_director_and_manager_upload(http, session):
    pid, _ = await _package(session)
    agent = await make_agent(session)
    cashier = await make_user(session, UserRole.cashier)
    await session.commit()
    for u in (agent, cashier):
        r = await http.post(f"/packages/{pid}/photos", headers=staff_headers(u),
                            files={"file": ("a.jpg", _jpeg_with_gps(100, 100), "image/jpeg")})
        assert r.status_code == 403


async def test_replace_keeps_position_and_cover(http, session):
    pid, manager = await _package(session)
    h = staff_headers(manager)
    for _ in range(2):
        r = await http.post(f"/packages/{pid}/photos", headers=h,
                            files={"file": ("a.jpg", _jpeg_with_gps(800, 400), "image/jpeg")})
    first, second = r.json()["photos"]
    r = await http.put(f"/packages/{pid}/photos/{first}", headers=h,
                       files={"file": ("kesilgan.jpg", _jpeg_with_gps(1600, 800), "image/jpeg")})
    assert r.status_code == 200, r.text
    new_first, still_second = r.json()["photos"]
    assert still_second == second and new_first != first  # asosiy rasm o'z o'rnida, nomi yangi
    assert (await http.get(f"/public/photos/{first}")).status_code == 404
    assert (await http.get(f"/public/photos/{new_first}")).status_code == 200
