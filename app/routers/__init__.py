from app.routers.auth import router as auth_router
from app.routers.system import router as system_router
from app.routers.profile import router as profile_router
from app.routers.rag import router as rag_router
from app.routers.interview import router as interview_router
from app.routers.learner import router as learner_router
from app.routers.recommendation import router as recommendation_router
from app.routers.admin import router as admin_router
from app.routers.coding import router as coding_router

__all__ = [
    "auth_router",
    "system_router",
    "profile_router",
    "rag_router",
    "interview_router",
    "learner_router",
    "recommendation_router",
    "admin_router",
    "coding_router",
]
