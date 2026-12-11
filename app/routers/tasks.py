from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request, status, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.dependencies import get_page_user
from app.models import Task, User
from app.month_calendar import WEEKDAY_NAMES, build_weeks, grid_range, shift_month
from app.schemas.tasks import TaskCreateInput, TaskTitleInput
from app.services.tasks import (
    TaskNotFoundError,
    count_tasks_by_date,
    create_task,
    delete_task,
    get_task,
    list_tasks_for_date,
    rename_task,
    toggle_task_completed,
)
from app.templating import templates

router = APIRouter(tags=["Tasks"])

PageUser = Annotated[User, Depends(get_page_user)]
DbSession = Annotated[AsyncSession, Depends(get_session)]

TITLE_ERROR = "The task title must be 1-200 characters."


def parse_date(value: str | None) -> date:
    if value:
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            return date.today()
        if 2000 <= parsed.year <= 2100:
            return parsed
    return date.today()


def back_to(task_date: date) -> RedirectResponse:
    return RedirectResponse(
        f"/?date={task_date.isoformat()}",
        status_code=status.HTTP_303_SEE_OTHER,
    )


async def owned_task(session: AsyncSession, user: User, task_id: int) -> Task:
    try:
        return await get_task(session, user.id, task_id)
    except TaskNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found.",
        ) from None


async def render_planner(
    request: Request,
    session: AsyncSession,
    user: User,
    selected_date: date,
    error: str | None = None,
    status_code: int = 200,
    slide: str | None = None,
):
    tasks = await list_tasks_for_date(session, user.id, selected_date)
    today = date.today()

    grid_start, grid_end = grid_range(selected_date)
    counts = await count_tasks_by_date(session, user.id, grid_start, grid_end)

    return templates.TemplateResponse(
        request=request,
        name="planner.html",
        status_code=status_code,
        context={
            "page_title": "Daily Planner",
            "user": user,
            "tasks": tasks,
            "selected_date": selected_date,
            "prev_date": selected_date - timedelta(days=1),
            "next_date": selected_date + timedelta(days=1),
            "today": today,
            "error": error,
            "calendar_weeks": build_weeks(selected_date, today, counts),
            "weekday_names": WEEKDAY_NAMES,
            "prev_month": shift_month(selected_date, -1),
            "next_month": shift_month(selected_date, 1),
            "slide": slide if slide in ("prev", "next") else None,
        },
    )


@router.get("/", response_class=HTMLResponse)
async def planner(
    request: Request,
    user: PageUser,
    session: DbSession,
    day: Annotated[str | None, Query(alias="date")] = None,
    slide: str | None = None,
):
    return await render_planner(
        request, session, user, parse_date(day), slide=slide,
    )


@router.post("/tasks")
async def add_task(
    request: Request,
    user: PageUser,
    session: DbSession,
    title: Annotated[str, Form()],
    task_date: Annotated[date, Form()],
):
    try:
        data = TaskCreateInput(title=title, task_date=task_date)
    except ValidationError:
        return await render_planner(
            request, session, user, task_date,
            error=TITLE_ERROR, status_code=422,
        )

    await create_task(session, user.id, data)
    return back_to(task_date)


@router.post("/tasks/{task_id}/toggle")
async def toggle_task(
    task_id: int,
    user: PageUser,
    session: DbSession,
):
    task = await owned_task(session, user, task_id)
    await toggle_task_completed(session, task)
    return back_to(task.task_date)


@router.post("/tasks/{task_id}/edit")
async def edit_task(
    request: Request,
    task_id: int,
    user: PageUser,
    session: DbSession,
    title: Annotated[str, Form()],
):
    task = await owned_task(session, user, task_id)

    try:
        data = TaskTitleInput(title=title)
    except ValidationError:
        return await render_planner(
            request, session, user, task.task_date,
            error=TITLE_ERROR, status_code=422,
        )

    await rename_task(session, task, data)
    return back_to(task.task_date)


@router.post("/tasks/{task_id}/delete")
async def remove_task(
    task_id: int,
    user: PageUser,
    session: DbSession,
):
    task = await owned_task(session, user, task_id)
    task_date = task.task_date
    await delete_task(session, task)
    return back_to(task_date)