from fastapi import APIRouter
from app.api.v1.endpoints.approval import router as approval_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(approval_router, tags=["approval"])
