"""User management endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from sqlalchemy.orm import Session

from dms.api.dependencies import get_db
from dms.api.v1.schemas import EnrollmentResponse, UserDetailResponse, UserResponse, UserRole
from dms.repositories.user_repository import UserRepository
from dms.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


def _get_service(db: Session = Depends(get_db)) -> UserService:
    return UserService(db)


@router.get("", response_model=list[UserResponse], summary="List enrolled users")
async def list_users(service: UserService = Depends(_get_service)):
    """List all enrolled users with profile photo URLs."""
    return service.list_users()


@router.get("/{user_id}", response_model=UserDetailResponse, summary="Get user details")
async def get_user(user_id: str, service: UserService = Depends(_get_service)):
    """Get detailed information about an enrolled user."""
    return service.get_user(user_id)


@router.post("/enroll", response_model=EnrollmentResponse, status_code=201, summary="Enroll user")
async def enroll_user(
    request: Request,
    name: str = Form(..., min_length=1, max_length=100),
    role: UserRole = Form(default=UserRole.FRIEND),
    photos: list[UploadFile] = File(
        ..., description="1-5 face photos (JPEG/PNG)",
    ),
    service: UserService = Depends(_get_service),
):
    """Enroll a new user with face photos for recognition."""
    result = await service.enroll(name, role.value, photos)
    if result.get("embedding_count", 0) > 0:
        event_bus = request.app.state.event_bus
        event_bus.publish("user_enrolled", {
            "user_id": result["user_id"],
            "name": result["name"],
        })
    return result


@router.delete("/{user_id}", status_code=204, summary="Delete user")
async def delete_user(
    user_id: str,
    request: Request,
    service: UserService = Depends(_get_service),
    db: Session = Depends(get_db),
):
    """Delete a user and all their data (embeddings, photos)."""
    service.delete_user(user_id)
    if not UserRepository(db).has_any_users():
        request.app.state.event_bus.publish("all_users_deleted", {})


@router.delete("", summary="Privacy wipe")
async def delete_all_users(
    request: Request,
    service: UserService = Depends(_get_service),
):
    """Delete ALL user data — privacy wipe."""
    count = service.delete_all()
    if count > 0:
        request.app.state.event_bus.publish("all_users_deleted", {})
    return {"deleted": count, "message": "All user data deleted"}
