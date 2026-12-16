"""Mijozni Telegram akkauntiga bog'lash (rejadagi 8.6).

Telefon raqami faqat Telegram tasdiqlagan kontaktdan olinadi (bot `contact.user_id == from_user.id`
ni tekshiradi). Qo'lda yozilgan raqam bo'yicha bog'lash mumkin emas: aks holda istalgan odam
boshqa mijozning raqamini yozib, uning ma'lumotlarini ko'rib qoladi.
"""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import audit
from app.core.phone import normalize_phone
from app.models import Agent, Client
from app.models.enums import ClientSource

REFERRAL_PREFIX = "ag_"


async def agent_by_referral(session: AsyncSession, start_param: str | None) -> Agent | None:
    if not start_param or not start_param.startswith(REFERRAL_PREFIX):
        return None
    # Kod bazada kichik harflarda saqlanadi; havola qo'lda yozilsa "ag_Anvar" ham ishlasin
    code = start_param.removeprefix(REFERRAL_PREFIX).strip().lower()
    return (
        await session.execute(
            select(Agent).where(func.lower(Agent.referral_code) == code, Agent.is_active.is_(True))
        )
    ).scalar_one_or_none()


async def link_telegram_contact(
    session: AsyncSession,
    *,
    telegram_id: int,
    phone: str,
    full_name: str,
    referral_code: str | None = None,
) -> tuple[Client, str]:
    """Qaytaradi: (mijoz, natija) — natija: "existing", "linked" yoki "created"."""
    phone = normalize_phone(phone)

    client = (
        await session.execute(select(Client).where(Client.telegram_id == telegram_id))
    ).scalar_one_or_none()
    if client is not None:
        if not client.phone:
            client.phone = phone
        return client, "existing"

    # Agent yoki ofis avval kiritgan, hali Telegram'ga bog'lanmagan mijoz
    candidates = list(
        (
            await session.execute(
                select(Client)
                .where(Client.phone == phone, Client.telegram_id.is_(None))
                .order_by(Client.created_at.desc())
                .with_for_update()
            )
        ).scalars()
    )
    if candidates:
        client = candidates[0]
        client.telegram_id = telegram_id
        audit(
            session,
            action="link_telegram",
            entity="client",
            entity_id=client.id,
            client_id=client.id,
            new={"telegram_id": telegram_id, "duplicates_with_same_phone": len(candidates) - 1},
        )
        return client, "linked"

    # Yangi mijoz. Referal faqat yangi mijozga qo'llanadi: boshqa agentning mijozini "o'g'irlab" bo'lmaydi.
    agent = await agent_by_referral(session, referral_code)
    client = Client(
        telegram_id=telegram_id,
        phone=phone,
        full_name=full_name or phone,
        agent_id=agent.id if agent else None,
        source=ClientSource.agent if agent else ClientSource.bot,
    )
    session.add(client)
    await session.flush()
    audit(
        session,
        action="create",
        entity="client",
        entity_id=client.id,
        client_id=client.id,
        new={"source": client.source, "agent_id": client.agent_id},
    )
    return client, "created"
