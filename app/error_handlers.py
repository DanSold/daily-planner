from pathlib import Path



from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException


error_templates = Jinja2Templates(
    directory=str(Path(__file__).resolve().parent / "templates")
)


def render_error(request: Request, status_code: int, heading: str, message: str):
    return error_templates.TemplateResponse(
        request=request,
        name="error.html",
        status_code=status_code,
        context={
            "page_title": f"{status_code} · Daily Planner",
            "status_code": status_code,
            "heading": heading,
            "message": message,
            "user": None,
        },
    )



async def not_found(request: Request, exc: StarletteHTTPException):
    return render_error(
        request,
        404,
        "Page not found",
        "This page may have moved, or the address may be incorrect.",
    )



async def server_error(request: Request, exc: Exception):
    try:
        return render_error(
            request,
            500,
            "Something went wrong",
            "We couldn't complete your request. Please try again later.",
        )
    except Exception:
        return PlainTextResponse("Internal Server Error", status_code=500)

def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(404, not_found)
    app.add_exception_handler(500, server_error)