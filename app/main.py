from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.dependencies import LoginRequired
from app.routers.auth import router as auth_router
from app.routers.tasks import router as tasks_router
from app.templating import BASE_DIR

from app.error_handlers import register_error_handlers

app = FastAPI(title="Daily Planner")

register_error_handlers(app)

app.mount(
    "/static",
    StaticFiles(directory=str(BASE_DIR / "static")),
    name="static",
)

app.include_router(auth_router)
app.include_router(tasks_router)


@app.exception_handler(LoginRequired)
async def handle_login_required(request: Request, exc: LoginRequired):
    return RedirectResponse("/login", status_code=status.HTTP_303_SEE_OTHER)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(
        request: Request,
        exc: RequestValidationError,
) -> JSONResponse:
    errors = [
        {
            "loc": list(error["loc"]),
            "msg": error["msg"],
            "type": error["type"],
        }
        for error in exc.errors()
    ]

    return JSONResponse(status_code=422, content={"detail": errors})


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/__test-500", include_in_schema=False)
async def test_error_page():
    raise RuntimeError("Local error-page test")
