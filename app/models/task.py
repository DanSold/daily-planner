from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.user import User


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    title: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    task_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )

    is_completed: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=false(),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    
    owner: Mapped["User"] = relationship(back_populates="tasks")

    __table_args__ = (
        CheckConstraint("length(trim(title)) > 0", name="ck_tasks_title_not_empty"),
        
        Index("ix_tasks_user_id_task_date", "user_id", "task_date"),
    )

    def __repr__(self) -> str:
        return f"Task(id={self.id!r}, title={self.title!r}, task_date={self.task_date!r})"