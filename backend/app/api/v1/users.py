"""用户模块路由控制器（/api/v1/users）。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.storage import assert_user_owned_media_key, storage_client
from app.models.user import User
from app.schemas.auth import UpdateProfileRequest, UserProfile
from app.schemas.common import ApiResponse, success_response

router = APIRouter(prefix="/users", tags=["Users"])


def _build_user_profile(user: User) -> UserProfile:
    return UserProfile(
        id=user.id,
        account=user.account,
        nickname=user.nickname,
        avatar_url=storage_client.build_public_url(user.avatar_key),
    )


@router.get(
    "/me",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[UserProfile],
    summary="获取当前登录用户信息",
)
async def get_my_profile(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse[UserProfile]:
    return success_response(
        data=_build_user_profile(current_user),
        request_id=getattr(request.state, "request_id", None),
    )


@router.patch(
    "/me",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[UserProfile],
    summary="更新当前用户昵称与头像",
)
async def update_my_profile(
    payload: UpdateProfileRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ApiResponse[UserProfile]:
    if "nickname" in payload.model_fields_set and payload.nickname is not None:
        current_user.nickname = payload.nickname

    if "avatar_key" in payload.model_fields_set:
        if payload.avatar_key:
            current_user.avatar_key = assert_user_owned_media_key(
                current_user.id,
                payload.avatar_key,
            )
        else:
            current_user.avatar_key = None

    await db.commit()
    await db.refresh(current_user)
    return success_response(
        data=_build_user_profile(current_user),
        request_id=getattr(request.state, "request_id", None),
    )
