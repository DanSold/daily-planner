from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Task
from app.schemas.tasks import TaskCreateInput, TaskTitleInput


class TaskNotFoundError(Exception):
    pass


async def list_tasks_for_date(
    session: AsyncSession,
    user_id: int,
    task_date: date,
) -> list[Task]:
    result = await session.execute(
        select(Task)
        .where(Task.user_id == user_id, Task.task_date == task_date)
        .order_by(Task.is_completed, Task.created_at, Task.id)
    )
    return list(result.scalars())


async def count_tasks_by_date(
    session: AsyncSession,
    user_id: int,
    start: date,
    end: date,
) -> dict[date, tuple[int, int]]:
    """Return {date: (total, completed)} for the user's tasks in a date range."""
    done_count = func.count().filter(Task.is_completed)
    result = await session.execute(
        select(Task.task_date, func.count(), done_count)
        .where(
            Task.user_id == user_id,
            Task.task_date >= start,
            Task.task_date <= end,
        )
        .group_by(Task.task_date)
    )
    return {task_date: (total, done) for task_date, total, done in result.all()}


async def get_task(
    session: AsyncSession,
    user_id: int,
    task_id: int,
) -> Task:
    result = await session.execute(
        select(Task).where(Task.id == task_id, Task.user_id == user_id)
    )
    task = result.scalar_one_or_none()

    if task is None:
        raise TaskNotFoundError()

    return task


async def create_task(
    session: AsyncSession,
    user_id: int,
    data: TaskCreateInput,
) -> Task:
    task = Task(
        user_id=user_id,
        title=data.title,
        task_date=data.task_date,
    )
    session.add(task)
    await session.commit()
    await session.refresh(task)
    return task


async def rename_task(
    session: AsyncSession,
    task: Task,
    data: TaskTitleInput,
) -> Task:
    task.title = data.title
    await session.commit()
    return task


async def toggle_task_completed(
    session: AsyncSession,
    task: Task,
) -> Task:
    task.is_completed = not task.is_completed
    await session.commit()
    return task


async def delete_task(session: AsyncSession, task: Task) -> None:
    await session.delete(task)
    await session.commit()