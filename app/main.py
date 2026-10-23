from fastapi import FastAPI

from app.api.routes.auth import router as auth_router
from app.api.routes.competencies import router as competencies_router
from app.api.routes.users import router as users_router
from app.api.routes.assessment_instruments import (
    router as assessment_instruments_router,
)
from app.api.routes.assessment_versions import (
    router as assessment_versions_router,
)

from app.api.routes.questions import (
    router as questions_router,
)

app = FastAPI(
    title="SoftSkills Lab API",
    description="API responsável pelo backend da plataforma SoftSkills Lab",
    version="0.1.0",
)

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(competencies_router)
app.include_router(assessment_instruments_router)
app.include_router(assessment_versions_router)
app.include_router(questions_router)


@app.get("/")
def root():
    return {"message": "SoftSkills Lab API"}


@app.get("/health")
def health():
    return {"status": "ok"}
