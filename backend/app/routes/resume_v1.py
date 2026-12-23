from fastapi import APIRouter, Depends

from app.deps import require_user
from app.models.schemas import (ResumeDiagnoseRequest, ResumeDiagnoseResponse,
                                ResumeTailorRequest, ResumeTailorResponse)
from app.services import jd_tailor_service, usage_store

router = APIRouter(prefix='/v1/resume')


@router.post('/diagnose', response_model=ResumeDiagnoseResponse)
async def diagnose(payload: ResumeDiagnoseRequest, user=Depends(require_user)):
    result = await jd_tailor_service.diagnose(payload)
    usage_store.record_event(user, 'diagnose', result.meta.provider)
    return result


@router.post('/tailor', response_model=ResumeTailorResponse)
async def tailor(payload: ResumeTailorRequest, user=Depends(require_user)):
    result = await jd_tailor_service.tailor(payload)
    usage_store.record_event(user, 'tailor', result.meta.provider)
    return result
