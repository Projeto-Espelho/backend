"""Authenticated contracts for incentives, activity signals and voluntary participation."""
from uuid import UUID
from fastapi import APIRouter,Depends,Query
from sqlalchemy.orm import Session
from app.api.dependencies.auth import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.persuasion import PreferencePatch,PreferenceResponse,PersuasiveProfileResponse,StrategyExposure
from app.schemas.engagement import (GoalCreate,GoalPatch,GoalResponse,GoalSuggestion,ReminderResponse,ReminderAction,InteractionStart,InteractionSignal,InteractionResponse,ExperienceInput,EventReceipt,AchievementResponse,EngagementMetrics)
from app.schemas.social import SocialConsent,ChallengeResponse,ResearchConsent,ParticipationResponse,StudyResponse
from app.services import (preference_service,persuasion_service,goal_service,reminder_service,achievement_service,social_service,engagement_service,research_service)

router=APIRouter()

@router.get('/learning-preferences',response_model=PreferenceResponse,tags=['Learning preferences'])
def preferences(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return preference_service.get_preferences(db,user.id)

@router.patch('/learning-preferences',response_model=PreferenceResponse,tags=['Learning preferences'])
def preferences_update(data:PreferencePatch,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return preference_service.update_preferences(db,user.id,data)

@router.get('/persuasive-profile',response_model=PersuasiveProfileResponse,tags=['Persuasion'],summary='Deterministic strategy selection; preferences and research control override personality')
def persuasive_profile(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return persuasion_service.profile(db,user.id)

@router.post('/strategy-exposures',response_model=EventReceipt,tags=['Persuasion'],summary='Record a presentation/use signal from the authenticated client, distinct from selection')
def exposure(data:StrategyExposure,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return persuasion_service.exposure(db,user.id,data)

@router.get('/learning-goals',response_model=list[GoalResponse],tags=['Learning goals'])
def goals(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return goal_service.list_goals(db,user.id)

@router.get('/learning-goals/suggestions',response_model=list[GoalSuggestion],tags=['Learning goals'])
def suggested_goals(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return goal_service.suggestions(db,user.id)

@router.post('/learning-goals',response_model=GoalResponse,tags=['Learning goals'])
def create_goal(data:GoalCreate,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return goal_service.create(db,user.id,data)

@router.patch('/learning-goals/{goal_id}',response_model=GoalResponse,tags=['Learning goals'])
def edit_goal(goal_id:UUID,data:GoalPatch,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return goal_service.update(db,user.id,goal_id,data)

@router.get('/learning-reminders',response_model=list[ReminderResponse],tags=['Internal reminders'],summary='Generate on demand under consent, quiet hours and a rolling1/day,3/week ceiling; no external delivery')
def reminders(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return reminder_service.available(db,user.id)

@router.patch('/learning-reminders/{reminder_id}',response_model=ReminderResponse,tags=['Internal reminders'])
def reminder_action(reminder_id:UUID,data:ReminderAction,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return reminder_service.interact(db,user.id,reminder_id,data)

@router.get('/learning-achievements',response_model=list[AchievementResponse],tags=['Achievements'])
def achievements(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return achievement_service.list_achievements(db,user.id)

@router.get('/learning-challenges',response_model=list[ChallengeResponse],tags=['Voluntary social learning'])
def challenges(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return social_service.catalog(db,user.id)

@router.get('/learning-challenges/{challenge_id}',response_model=ChallengeResponse,tags=['Voluntary social learning'])
def challenge(challenge_id:UUID,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return social_service.detail(db,user.id,challenge_id)

@router.post('/learning-challenges/{challenge_id}/join',response_model=ChallengeResponse,tags=['Voluntary social learning'])
def challenge_join(challenge_id:UUID,data:SocialConsent,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return social_service.join(db,user.id,challenge_id,data)

@router.post('/learning-challenges/{challenge_id}/leave',response_model=ChallengeResponse,tags=['Voluntary social learning'])
def challenge_leave(challenge_id:UUID,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return social_service.leave(db,user.id,challenge_id)

@router.get('/engagement',response_model=EngagementMetrics,tags=['Engagement'],summary='Real records and bounded client signals; elapsed time is not active learning time')
def engagement(days:int=Query(30,ge=1,le=366),db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return engagement_service.metrics(db,user.id,days)

@router.post('/interaction-sessions',response_model=InteractionResponse,tags=['Engagement'])
def interaction(data:InteractionStart,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return engagement_service.start_interaction(db,user.id,data)

@router.post('/interaction-sessions/{session_id}/signals',response_model=InteractionResponse,tags=['Engagement'],summary='Monotonic sequence; server time; both bounding signals active; gaps above90s excluded')
def signal(session_id:UUID,data:InteractionSignal,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return engagement_service.signal(db,user.id,session_id,data)

@router.post('/interaction-sessions/{session_id}/close',response_model=InteractionResponse,tags=['Engagement'])
def close_interaction(session_id:UUID,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return engagement_service.close_interaction(db,user.id,session_id)

@router.post('/activity-attempts/{attempt_id}/experience',response_model=EventReceipt,tags=['Engagement'])
def experience(attempt_id:UUID,data:ExperienceInput,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return engagement_service.rate(db,user.id,attempt_id,data)

@router.get('/research-studies',response_model=list[StudyResponse],tags=['Research participation'],summary='No automatic enrollment; inactive studies are not offered')
def studies(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return research_service.studies(db,user.id)

@router.post('/research-studies/{study_id}/enroll',response_model=ParticipationResponse,tags=['Research participation'],summary='Versioned explicit consent and persistent randomized1:1 assignment')
def enroll(study_id:UUID,data:ResearchConsent,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return research_service.enroll(db,user.id,study_id,data)

@router.post('/research-studies/{study_id}/withdraw',response_model=ParticipationResponse,tags=['Research participation'])
def withdraw(study_id:UUID,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return research_service.withdraw(db,user.id,study_id)
