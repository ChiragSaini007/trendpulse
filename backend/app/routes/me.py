"""Current-session identity — lets the frontend fetch "who am I / what workspace am I in"
once from a verified session, instead of every page re-deriving it."""

from fastapi import APIRouter, Depends

from app.security.clerk_auth import get_current_user

router = APIRouter(prefix="/api/me", tags=["me"])


@router.get("")
async def get_me(current_user: dict = Depends(get_current_user)):
    return current_user
