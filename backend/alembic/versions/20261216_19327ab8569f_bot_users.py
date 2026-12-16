"""bot users

Botga yozgan va Mini App'ni ochgan har bir Telegram akkaunt (dashboard: "Foydalanuvchilar").
Telegram'i ulangan mavjud mijozlar ham shu jadvalga ko'chiriladi.

Revision ID: 19327ab8569f
Revises: 351f1b4fbdbf
Create Date: 2026-12-16 21:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = '19327ab8569f'
down_revision: str | None = '351f1b4fbdbf'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'bot_users',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('telegram_id', sa.BigInteger(), nullable=False),
        sa.Column('first_name', sa.String(length=128), server_default='', nullable=False),
        sa.Column('username', sa.String(length=64), nullable=True),
        sa.Column('first_seen_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('last_seen_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('miniapp_first_at', postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.Column('miniapp_last_at', postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_bot_users')),
        sa.UniqueConstraint('telegram_id', name=op.f('uq_bot_users_telegram_id')),
    )
    op.create_index(op.f('ix_bot_users_last_seen_at'), 'bot_users', ['last_seen_at'], unique=False)
    op.execute(
        "INSERT INTO bot_users (telegram_id, first_name, first_seen_at, last_seen_at) "
        "SELECT telegram_id, left(full_name, 128), created_at, created_at FROM clients "
        "WHERE telegram_id IS NOT NULL ON CONFLICT (telegram_id) DO NOTHING"
    )


def downgrade() -> None:
    op.drop_index(op.f('ix_bot_users_last_seen_at'), table_name='bot_users')
    op.drop_table('bot_users')
