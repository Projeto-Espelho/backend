from uuid import UUID
from fastapi import APIRouter,Depends
from sqlalchemy.orm import Session
from app.api.dependencies.auth import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.practical import PracticalStart,PracticalAnswers,PracticalSessionResponse,PracticalAvailability,PracticalEvolution
from app.services import practical_service as service
router=APIRouter(tags=['Practical assessment'])

@router.get('/learning-paths/{path_id}/practical-assessments',response_model=PracticalAvailability)
def available(path_id:UUID,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return service.availability(db,user.id,path_id)

@router.post('/learning-paths/{path_id}/practical-assessments',response_model=PracticalSessionResponse,summary='Start a paired initial/final practical form; never blocks educational content')
def start(path_id:UUID,data:PracticalStart,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return service.start(db,user.id,path_id,data)

@router.get('/practical-assessments/{session_id}',response_model=PracticalSessionResponse)
def detail(session_id:UUID,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return service.get_session(db,user.id,session_id)

@router.post('/practical-assessments/{session_id}/responses',response_model=PracticalSessionResponse)
def answers(session_id:UUID,data:PracticalAnswers,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return service.answer(db,user.id,session_id,data)

@router.post('/practical-assessments/{session_id}/complete',response_model=PracticalSessionResponse,summary='Score 1 per reference option; initial answer keys stay hidden until the final form is complete')
def complete(session_id:UUID,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return service.complete(db,user.id,session_id)

@router.get('/learning-paths/{path_id}/evolution',response_model=PracticalEvolution)
def evolution(path_id:UUID,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return service.evolution(db,user.id,path_id)
