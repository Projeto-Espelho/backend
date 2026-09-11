from fastapi import APIRouter

router = APIRouter(
    prefix="/auth",
    tags=["Auth"]
)

@router.post("/register")
def register():
    return {
        "message": "Cadastro de usuário"
    }


@router.post("/login")
def login():
    return {
        "message": "Login de usuário"
    }