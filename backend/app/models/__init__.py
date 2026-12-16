"""Barcha modellar shu yerda import qilinadi, shunda Alembic ularni ko'radi."""

from app.models.agent import Agent
from app.models.audit import AppSetting, AuditLog
from app.models.booking import Booking
from app.models.bot_user import BotUser
from app.models.client import Client
from app.models.commission import Commission
from app.models.document import Document
from app.models.group import Group
from app.models.notification import Broadcast, Notification
from app.models.package import Package
from app.models.passenger import Passenger
from app.models.payment import Payment
from app.models.story import Story, StoryComment, StoryLike
from app.models.user import User

__all__ = [
    "Agent",
    "AppSetting",
    "AuditLog",
    "Booking",
    "BotUser",
    "Broadcast",
    "Client",
    "Commission",
    "Document",
    "Group",
    "Notification",
    "Package",
    "Passenger",
    "Payment",
    "Story",
    "StoryComment",
    "StoryLike",
    "User",
]
