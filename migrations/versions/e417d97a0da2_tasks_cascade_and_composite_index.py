"""tasks cascade and composite index

Revision ID: e417d97a0da2
Revises: 092fa28b7e23
Create Date: 2026-12-01 12:18:54.580244

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e417d97a0da2'
down_revision: Union[str, Sequence[str], None] = '092fa28b7e23'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_constraint('tasks_user_id_fkey', 'tasks', type_='foreignkey')
    op.create_foreign_key(
        'tasks_user_id_fkey', 'tasks', 'users',
        ['user_id'], ['id'], ondelete='CASCADE',
    )
    op.create_check_constraint(
        'ck_tasks_title_not_empty', 'tasks', 'length(trim(title)) > 0'
    )
    op.drop_index(op.f('ix_tasks_task_date'), table_name='tasks')
    op.drop_index(op.f('ix_tasks_user_id'), table_name='tasks')
    op.create_index(
        'ix_tasks_user_id_task_date', 'tasks', ['user_id', 'task_date']
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_tasks_user_id_task_date', table_name='tasks')
    op.create_index(op.f('ix_tasks_user_id'), 'tasks', ['user_id'])
    op.create_index(op.f('ix_tasks_task_date'), 'tasks', ['task_date'])
    op.drop_constraint('ck_tasks_title_not_empty', 'tasks', type_='check')
    op.drop_constraint('tasks_user_id_fkey', 'tasks', type_='foreignkey')
    op.create_foreign_key(
        'tasks_user_id_fkey', 'tasks', 'users', ['user_id'], ['id']
    )