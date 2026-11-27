"""login record lookup indexes

Revision ID: 0004_login_record_indexes
Revises: 0003_password_expiry
Create Date: 2026-11-27

"""
from typing import Sequence, Union

from alembic import op
from sqlalchemy import inspect


revision: str = '0004_login_record_indexes'
down_revision: Union[str, None] = '0003_password_expiry'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_USER_INDEX = 'ix_login_record_user_id_id'
_IP_INDEX = 'ix_login_record_ip_id'


def _index_names() -> set[str]:
    return {index['name'] for index in inspect(op.get_bind()).get_indexes('login_record')}


def upgrade() -> None:
    existing = _index_names()
    if _USER_INDEX not in existing:
        op.create_index(_USER_INDEX, 'login_record', ['user_id', 'id'])
    if _IP_INDEX not in existing:
        op.create_index(_IP_INDEX, 'login_record', ['ip', 'id'])


def downgrade() -> None:
    existing = _index_names()
    if _IP_INDEX in existing:
        op.drop_index(_IP_INDEX, table_name='login_record')
    if _USER_INDEX in existing:
        op.drop_index(_USER_INDEX, table_name='login_record')
