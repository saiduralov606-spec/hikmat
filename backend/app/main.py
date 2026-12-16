from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api import (
    agents, auth, bookings, clients, dashboard, documents, me, packages, public, reports, settings, stories,
)
from app.services.errors import ServiceError

app = FastAPI(title="Hikmat Travel API", version="0.1.0")


@app.exception_handler(ServiceError)
async def service_error_handler(_: Request, exc: ServiceError) -> JSONResponse:
    # Sessiya commit qilinmagani uchun o'zgarishlar avtomatik bekor bo'ladi
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


for r in (
    auth.router, public.router, me.router, dashboard.router,
    packages.router, clients.router, bookings.router, documents.router, agents.router,
    settings.router, reports.router, stories.router,
):
    app.include_router(r)


@app.get("/health", tags=["system"])
async def health():
    return {"status": "ok"}
