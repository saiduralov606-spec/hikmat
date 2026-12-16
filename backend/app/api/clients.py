from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_, select

from app.core.audit import audit
from app.core.permissions import SessionDep, agent_id_of, require_roles
from app.core.phone import InvalidPhone, normalize_phone
from app.models import Booking, Client, User
from app.models.enums import ClientSource, UserRole
from app.schemas.common import ClientIn, ClientOut, ClientUpdate

router = APIRouter(prefix="/clients", tags=["clients"])

Viewer = Annotated[
    User,
    Depends(require_roles(UserRole.director, UserRole.manager, UserRole.cashier, UserRole.agent)),
]
Editor = Annotated[
    User, Depends(require_roles(UserRole.director, UserRole.manager, UserRole.agent))
]


@router.get("", response_model=list[ClientOut])
async def list_clients(
    session: SessionDep, user: Viewer, q: str | None = None, limit: int = 50, offset: int = 0
):
    query = select(Client).order_by(Client.id.desc()).limit(min(limit, 200)).offset(offset)
    agent_id = agent_id_of(user)
    if agent_id is not None:
        query = query.where(Client.agent_id == agent_id)  # agent faqat o'z mijozlarini ko'radi
    if q and q.strip():
        like = f"%{q.strip()}%"
        conds = [Client.full_name.ilike(like)]
        digits = "".join(ch for ch in q if ch.isdigit())
        if len(digits) >= 3:
            conds.append(Client.phone.ilike(f"%{digits}%"))
        query = query.where(or_(*conds))
    clients = list((await session.execute(query)).scalars())
    counts = dict(
        (
            await session.execute(
                select(Booking.client_id, func.count())
                .where(Booking.client_id.in_([c.id for c in clients]))
                .group_by(Booking.client_id)
            )
        ).all()
    ) if clients else {}
    return [ClientOut.of(c, counts.get(c.id, 0)) for c in clients]


@router.post("", response_model=ClientOut, status_code=201)
async def create_client(data: ClientIn, session: SessionDep, user: Editor):
    try:
        phone = normalize_phone(data.phone)
    except InvalidPhone as e:
        raise HTTPException(400, str(e)) from None
    agent_id = agent_id_of(user)
    client = Client(
        full_name=data.full_name,
        phone=phone,
        agent_id=agent_id,
        source=ClientSource.agent if agent_id else data.source,
        notes=data.notes,
    )
    session.add(client)
    await session.flush()
    audit(session, action="create", entity="client", entity_id=client.id, user_id=user.id,
          new={"full_name": client.full_name, "phone": phone, "agent_id": agent_id})
    await session.commit()
    return ClientOut.of(client)


@router.get("/{client_id}", response_model=ClientOut)
async def get_client(client_id: int, session: SessionDep, user: Viewer):
    client = await session.get(Client, client_id)
    agent_id = agent_id_of(user)
    # Agentga begona mijoz "topilmadi" deb ko'rsatiladi: borligini ham bilmasin
    if client is None or (agent_id is not None and client.agent_id != agent_id):
        raise HTTPException(404, "Mijoz topilmadi")
    count = await session.scalar(select(func.count()).where(Booking.client_id == client.id))
    return ClientOut.of(client, count or 0)


@router.patch("/{client_id}", response_model=ClientOut)
async def update_client(client_id: int, data: ClientUpdate, session: SessionDep, user: Editor):
    client = await session.get(Client, client_id)
    agent_id = agent_id_of(user)
    if client is None or (agent_id is not None and client.agent_id != agent_id):
        raise HTTPException(404, "Mijoz topilmadi")
    changes = data.model_dump(exclude_unset=True)
    if changes.get("phone"):
        try:
            changes["phone"] = normalize_phone(changes["phone"])
        except InvalidPhone as e:
            raise HTTPException(400, str(e)) from None
    elif "phone" in changes:
        raise HTTPException(400, "Telefon raqami bo'sh bo'lishi mumkin emas")
    if "full_name" in changes and not changes["full_name"]:
        raise HTTPException(400, "Ism bo'sh bo'lishi mumkin emas")
    old = {k: getattr(client, k) for k in changes}
    for k, v in changes.items():
        setattr(client, k, v)
    audit(session, action="update", entity="client", entity_id=client.id, user_id=user.id,
          old=old, new=changes)
    await session.commit()
    count = await session.scalar(select(func.count()).where(Booking.client_id == client.id))
    return ClientOut.of(client, count or 0)
