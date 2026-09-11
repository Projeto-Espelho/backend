from fastapi import FastAPI
from app.api.routes import users, auth

app = FastAPI(
  title="SoftSkills Lab API",
  description="API responsável pelo backend da plataforma SoftSkills Lab",
  version="0.1.0",
)

app.include_router(auth.router)
app.include_router(users.router)

@app.get("/")
def root():
  return {"message": "SoftSkills Lab API"}

@app.get("/health")
def health():
  return {"status": "ok"}
