from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import CORS_ORIGINS
from app.core.errors import AssessmentError, DevelopmentError
from app.api.routes.activities import router as activities_router
from app.api.routes.recommendations import router as recommendations_router
from app.api.routes.activity_attempts import router as activity_attempts_router
from app.api.routes.assessments import router as assessments_router
from app.api.routes.question_options import router as question_options_router
from app.api.routes.question_competencies import router as question_competencies_router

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
app.include_router(question_options_router)
app.include_router(question_competencies_router)
from app.api.routes.assessment_recovery import router as assessment_recovery_router
from app.api.routes.learning_paths import router as learning_paths_router
app.include_router(assessment_recovery_router)
from app.api.routes.practical import router as practical_router
from app.api.routes.learning_support import router as learning_support_router
app.include_router(learning_paths_router)
app.include_router(practical_router)
app.include_router(learning_support_router)
app.include_router(assessments_router)
app.include_router(activities_router)
app.include_router(recommendations_router)
app.include_router(activity_attempts_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(AssessmentError)
@app.exception_handler(DevelopmentError)
async def assessment_error_handler(request: Request, error: AssessmentError | DevelopmentError) -> JSONResponse:
    return JSONResponse(status_code=error.status_code, content={"detail": str(error)})


@app.get("/")
def root():
    return {"message": "SoftSkills Lab API"}


@app.get("/health")
def health():
    return {"status": "ok"}
