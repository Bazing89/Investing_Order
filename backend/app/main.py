from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from scalar_fastapi import add_scalar_reference

from app.api.routes import (
    admin,
    analytics,
    auth,
    chat,
    chats,
    documents,
    embeddings,
    health,
    interviews,
    knowledge_assessments,
    personas,
    projects,
    users,
)
from app.core.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version=settings.app_version, debug=settings.debug)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    # the /api prefix is added here once, never on the routers themselves
    for module in (
        health,
        auth,
        users,
        chat,
        chats,
        projects,
        documents,
        analytics,
        interviews,
        knowledge_assessments,
        personas,
        admin,
        embeddings,
    ):
        app.include_router(module.router, prefix=settings.api_prefix)
    add_scalar_reference(app)

    @app.get("/", include_in_schema=False)
    def root() -> dict[str, str]:
        return {"message": f"{settings.app_name} is running, docs at /scalar"}

    return app


app = create_app()
