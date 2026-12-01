from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TaskTitleInput(BaseModel):
    title: str = Field(min_length=1, max_length=200)

    @field_validator("title", mode="before")
    @classmethod
    def clean_title(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value


class TaskCreateInput(TaskTitleInput):
    task_date: date


class TaskPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    task_date: date
    is_completed: bool