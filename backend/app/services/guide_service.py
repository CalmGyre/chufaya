"""旅游攻略管理、语音写攻略（含可选 AI 润色/云端 ASR）、图文插图与公开分享服务层。"""

import base64
import logging
import secrets
from datetime import UTC, datetime
from typing import Any

import httpx
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AppException, ErrorCode
from app.core.storage import assert_user_owned_media_key, storage_client
from app.models.city_photo_wall import CityPhotoWall
from app.models.travel_guide import TravelGuide
from app.schemas.common import PageData, format_cn_datetime
from app.schemas.guide import (
    AppendVoiceSegmentRequest,
    AudioTranscribeResponse,
    CreateGuideRequest,
    DeleteGuideResponse,
    GuideAttachedPhoto,
    GuideDetailItem,
    GuideShareResponse,
    GuideSummaryItem,
    UpdateGuideRequest,
    VoiceGuidePreviewResponse,
    VoiceGuideRequest,
)
from app.utils.city_catalog import find_city_in_catalog
from app.utils.query import escape_like
from app.utils.voice_guide import parse_voice_transcript, parse_voice_transcript_with_ai

logger = logging.getLogger(__name__)
MAX_GUIDE_CONTENT_CHARS = 20_000
MAX_GUIDE_TRANSCRIPT_CHARS = 20_000


def _utcnow_naive() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class GuideService:
    """个人旅游攻略 CRUD、语音智能生成攻略、图文混排插图与分享服务。"""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    def _to_summary(self, row: TravelGuide) -> GuideSummaryItem:
        return GuideSummaryItem(
            id=row.id,
            province=row.province,
            city=row.city,
            title=row.title,
            summary=row.summary,
            days=row.days,
            budget=row.budget,
            companion_type=row.companion_type,
            tags=list(row.tags_json or []),
            cover_url=storage_client.build_public_url(row.cover_key),
            source_type=row.source_type,
            voice_duration_sec=row.voice_duration_sec,
            status=row.status,
            created_at=format_cn_datetime(row.created_at),
            updated_at=format_cn_datetime(row.updated_at),
        )

    async def _sanitize_owned_photo_ids(
        self,
        user_id: int,
        photo_ids: list[int] | None,
    ) -> list[int] | None:
        if photo_ids is None:
            return None
        deduped = list(dict.fromkeys(pid for pid in photo_ids if isinstance(pid, int) and pid > 0))[:12]
        if not deduped:
            return []
        stmt = select(CityPhotoWall.id).where(
            CityPhotoWall.user_id == user_id,
            CityPhotoWall.id.in_(deduped),
            CityPhotoWall.deleted_at.is_(None),
        )
        owned = set((await self.db.execute(stmt)).scalars().all())
        return [pid for pid in deduped if pid in owned]

    async def _load_attached_photos(
        self,
        owner_user_id: int,
        photo_ids: list[int] | None,
    ) -> list[GuideAttachedPhoto]:
        if not photo_ids:
            return []
        stmt = select(CityPhotoWall).where(
            CityPhotoWall.user_id == owner_user_id,
            CityPhotoWall.id.in_(photo_ids),
            CityPhotoWall.deleted_at.is_(None),
        )
        rows = {row.id: row for row in (await self.db.execute(stmt)).scalars().all()}
        ordered: list[GuideAttachedPhoto] = []
        for pid in photo_ids:
            p = rows.get(pid)
            if p is None:
                continue
            ordered.append(
                GuideAttachedPhoto(
                    id=p.id,
                    title=p.title,
                    location_name=p.location_name,
                    image_url=storage_client.build_public_url(p.object_key),
                    thumb_url=storage_client.build_public_url(p.thumb_key),
                )
            )
        return ordered

    async def _to_detail(self, row: TravelGuide) -> GuideDetailItem:
        photo_ids = list(row.photo_ids_json or [])
        attached = await self._load_attached_photos(row.user_id, photo_ids)
        return GuideDetailItem(
            **self._to_summary(row).model_dump(),
            content=row.content,
            highlights=list(row.highlights_json or []),
            voice_audio_url=storage_client.build_public_url(row.voice_audio_key),
            voice_transcript=row.voice_transcript,
            share_code=row.share_code,
            photo_ids=photo_ids,
            attached_photos=attached,
        )

    async def create_guide(self, user_id: int, payload: CreateGuideRequest) -> GuideDetailItem:
        """手动创建旅游攻略（支持关联城市照片墙插图）。"""
        safe_cover_key = assert_user_owned_media_key(user_id, payload.cover_key)
        safe_photo_ids = await self._sanitize_owned_photo_ids(user_id, payload.photo_ids)
        catalog = find_city_in_catalog(payload.city)
        city = catalog.city if catalog and payload.city in catalog.aliases else payload.city
        province = payload.province or (catalog.province if catalog else None)
        summary = payload.summary or payload.content.replace("\n", " ")[:120]

        guide = TravelGuide(
            user_id=user_id,
            province=province,
            city=city,
            title=payload.title,
            summary=summary,
            content=payload.content,
            days=payload.days,
            budget=payload.budget,
            companion_type=payload.companion_type,
            tags_json=payload.tags,
            highlights_json=payload.highlights,
            cover_key=safe_cover_key,
            photo_ids_json=safe_photo_ids,
            source_type="manual",
            status=payload.status,
        )
        self.db.add(guide)
        await self.db.commit()
        await self.db.refresh(guide)
        return await self._to_detail(guide)

    async def create_from_voice(
        self,
        user_id: int,
        payload: VoiceGuideRequest,
    ) -> VoiceGuidePreviewResponse:
        """语音写攻略：解析口述内容（支持可选 AI LLM 润色），可保存草稿或仅预览。"""
        if not payload.transcript:
            raise AppException(
                code=ErrorCode.VOICE_TRANSCRIPTION_FAILED,
                message="未获取到有效语音转写文本，请重新录音或传入 transcript",
                http_status=400,
            )

        safe_cover_key = assert_user_owned_media_key(user_id, payload.cover_key)
        safe_audio_key = assert_user_owned_media_key(user_id, payload.audio_key)
        safe_photo_ids = await self._sanitize_owned_photo_ids(user_id, payload.photo_ids)

        parsed = await parse_voice_transcript_with_ai(
            payload.transcript,
            city_hint=payload.city,
            province_hint=payload.province,
            title_hint=payload.title,
            days_hint=payload.days,
            budget_hint=payload.budget,
            companion_hint=payload.companion_type,
            use_ai_polish=payload.use_ai_polish,
        )

        if not payload.save_as_draft:
            attached = await self._load_attached_photos(user_id, safe_photo_ids)
            preview = GuideDetailItem(
                id=0,
                province=parsed.province,
                city=parsed.city,
                title=parsed.title,
                summary=parsed.summary,
                content=parsed.content,
                days=parsed.days,
                budget=parsed.budget,
                companion_type=parsed.companion_type,
                tags=parsed.tags,
                highlights=parsed.highlights,
                cover_url=storage_client.build_public_url(safe_cover_key),
                source_type="voice",
                voice_audio_url=storage_client.build_public_url(safe_audio_key),
                voice_duration_sec=payload.duration_sec,
                voice_transcript=payload.transcript,
                status=payload.status,
                photo_ids=safe_photo_ids or [],
                attached_photos=attached,
                created_at=None,
                updated_at=None,
            )
            return VoiceGuidePreviewResponse(
                saved=False,
                guide_id=None,
                ai_enhanced=parsed.ai_enhanced,
                parsed=preview,
            )

        guide = TravelGuide(
            user_id=user_id,
            province=parsed.province,
            city=parsed.city,
            title=parsed.title,
            summary=parsed.summary,
            content=parsed.content,
            days=parsed.days,
            budget=parsed.budget,
            companion_type=parsed.companion_type,
            tags_json=parsed.tags,
            highlights_json=parsed.highlights,
            cover_key=safe_cover_key,
            photo_ids_json=safe_photo_ids,
            source_type="voice",
            voice_audio_key=safe_audio_key,
            voice_duration_sec=payload.duration_sec,
            voice_transcript=payload.transcript,
            status=payload.status,
        )
        self.db.add(guide)
        await self.db.commit()
        await self.db.refresh(guide)

        detail = await self._to_detail(guide)
        return VoiceGuidePreviewResponse(
            saved=True,
            guide_id=guide.id,
            ai_enhanced=parsed.ai_enhanced,
            parsed=detail,
        )

    @staticmethod
    def _infer_audio_format(filename: str, content_type: str) -> str:
        ext_map = {
            "wav": "wav",
            "mp3": "mp3",
            "mpeg": "mp3",
            "webm": "webm",
            "m4a": "m4a",
            "mp4": "mp4",
            "ogg": "ogg",
            "aac": "aac",
            "flac": "flac",
        }
        lower_name = (filename or "").lower()
        if "." in lower_name:
            ext = lower_name.rsplit(".", 1)[-1]
            if ext in ext_map:
                return ext_map[ext]
        lower_ct = (content_type or "").lower()
        for key, fmt in ext_map.items():
            if key in lower_ct:
                return fmt
        return "wav"

    @staticmethod
    def _is_multimodal_audio_model(model_name: str) -> bool:
        lowered = (model_name or "").lower()
        return any(token in lowered for token in ("omni", "qwen-audio", "gpt-4o-audio", "gpt-4o-mini-audio"))

    async def _transcribe_via_chat_audio(
        self,
        client: httpx.AsyncClient,
        audio_bytes: bytes,
        filename: str,
        content_type: str,
    ) -> str:
        audio_fmt = self._infer_audio_format(filename, content_type)
        mime = content_type.split(";", 1)[0].strip() if content_type else f"audio/{audio_fmt}"
        if not mime.startswith("audio/"):
            mime = f"audio/{audio_fmt}"
        audio_b64 = base64.b64encode(audio_bytes).decode("ascii")
        url = f"{settings.ASR_BASE_URL.rstrip('/')}/chat/completions"
        req_body: dict[str, Any] = {
            "model": settings.ASR_MODEL,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "input_audio",
                            "input_audio": {
                                "data": f"data:{mime};base64,{audio_b64}",
                                "format": audio_fmt,
                            },
                        },
                        {
                            "type": "text",
                            "text": "请将这段音频中的语音准确逐字转写为纯文本，只输出转写内容本身，不要添加任何解释或前缀。",
                        },
                    ],
                }
            ],
            "temperature": 0.0,
        }
        if "qwen" in settings.ASR_MODEL.lower() or "aliyuncs.com" in settings.ASR_BASE_URL.lower():
            req_body["enable_thinking"] = False

        resp = await client.post(
            url,
            headers={
                "Authorization": f"Bearer {settings.ASR_API_KEY}",
                "Content-Type": "application/json",
            },
            json=req_body,
        )
        resp.raise_for_status()
        body = resp.json()
        content = body["choices"][0]["message"].get("content")
        if isinstance(content, list):
            parts = [str(p.get("text") or "") for p in content if isinstance(p, dict)]
            return "".join(parts).strip()
        return str(content or "").strip()

    async def transcribe_audio(
        self,
        audio_bytes: bytes,
        filename: str,
        content_type: str,
    ) -> AudioTranscribeResponse:
        """调用云端 ASR 接口将录音转写为文本（自动适配 OpenAI Whisper 与通义 Omni 多模态语音协议）。"""
        if not settings.ASR_API_KEY:
            raise AppException(
                code=ErrorCode.VOICE_TRANSCRIPTION_FAILED,
                message="服务端尚未配置云端语音识别 API（ASR_API_KEY），请使用浏览器实时语音或手动编辑文本",
                http_status=503,
            )
        if not audio_bytes or len(audio_bytes) > settings.MAX_UPLOAD_AUDIO_BYTES:
            raise AppException(
                code=ErrorCode.VALIDATION_ERROR,
                message="录音文件为空或超出大小限制（最大 20MB）",
                http_status=400,
            )
        base_url = settings.ASR_BASE_URL.rstrip("/")
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                if self._is_multimodal_audio_model(settings.ASR_MODEL):
                    text = await self._transcribe_via_chat_audio(client, audio_bytes, filename, content_type)
                else:
                    url = f"{base_url}/audio/transcriptions"
                    resp = await client.post(
                        url,
                        headers={"Authorization": f"Bearer {settings.ASR_API_KEY}"},
                        data={"model": settings.ASR_MODEL, "language": "zh"},
                        files={"file": (filename or "voice.webm", audio_bytes, content_type or "audio/webm")},
                    )
                    if resp.status_code == 404:
                        text = await self._transcribe_via_chat_audio(client, audio_bytes, filename, content_type)
                    else:
                        resp.raise_for_status()
                        body = resp.json()
                        text = str(body.get("text") or "").strip()

                if not text:
                    raise AppException(
                        code=ErrorCode.VOICE_TRANSCRIPTION_FAILED,
                        message="未能从音频中识别到有效语音内容",
                        http_status=400,
                    )
                return AudioTranscribeResponse(transcript=text, provider=settings.ASR_MODEL)
        except AppException:
            raise
        except Exception as exc:
            logger.warning("Cloud ASR transcription failed (%s)", type(exc).__name__)
            raise AppException(
                code=ErrorCode.VOICE_TRANSCRIPTION_FAILED,
                message="云端语音转写服务暂不可用，请稍后重试",
                http_status=502,
            ) from exc

    async def append_voice_segment(
        self,
        user_id: int,
        guide_id: int,
        payload: AppendVoiceSegmentRequest,
    ) -> GuideDetailItem:
        """向已有攻略追加一段语音口述内容并合并标签与亮点。"""
        guide = await self._get_owned_guide(user_id, guide_id)
        safe_audio_key = assert_user_owned_media_key(user_id, payload.audio_key)

        parsed = parse_voice_transcript(payload.transcript, city_hint=guide.city)
        section_heading = payload.section_title or "语音补充记录"

        appended_md = f"\n\n## {section_heading}\n- {payload.transcript}"
        next_content = f"{guide.content.rstrip()}{appended_md}"
        if len(next_content) > MAX_GUIDE_CONTENT_CHARS:
            raise AppException(
                code=ErrorCode.VALIDATION_ERROR,
                message=f"攻略正文总长度不能超过 {MAX_GUIDE_CONTENT_CHARS} 字符",
                http_status=400,
            )

        next_transcript = (
            f"{guide.voice_transcript}\n{payload.transcript}"
            if guide.voice_transcript
            else payload.transcript
        )
        if len(next_transcript) > MAX_GUIDE_TRANSCRIPT_CHARS:
            raise AppException(
                code=ErrorCode.VALIDATION_ERROR,
                message=f"语音转写累计长度不能超过 {MAX_GUIDE_TRANSCRIPT_CHARS} 字符",
                http_status=400,
            )

        guide.content = next_content
        guide.voice_transcript = next_transcript
        if safe_audio_key:
            guide.voice_audio_key = safe_audio_key
        if payload.duration_sec:
            guide.voice_duration_sec = (guide.voice_duration_sec or 0) + payload.duration_sec

        merged_tags = list(guide.tags_json or [])
        for tag in parsed.tags:
            if tag not in merged_tags and len(merged_tags) < 10:
                merged_tags.append(tag)
        guide.tags_json = merged_tags

        merged_highlights = list(guide.highlights_json or [])
        for hl in parsed.highlights:
            if hl not in merged_highlights and len(merged_highlights) < 10:
                merged_highlights.append(hl)
        guide.highlights_json = merged_highlights

        if guide.days is None and parsed.days is not None:
            guide.days = parsed.days
        if guide.budget is None and parsed.budget is not None:
            guide.budget = parsed.budget

        await self.db.commit()
        await self.db.refresh(guide)
        return await self._to_detail(guide)

    async def create_share_link(self, user_id: int, guide_id: int) -> GuideShareResponse:
        """为攻略生成公开只读分享码（自动设为已发布状态），便于发给旅游搭子免登录浏览。"""
        guide = await self._get_owned_guide(user_id, guide_id)
        if not guide.share_code:
            guide.share_code = secrets.token_urlsafe(9)[:12]
        if guide.status != "published":
            guide.status = "published"
        await self.db.commit()
        await self.db.refresh(guide)
        return GuideShareResponse(
            guide_id=guide.id,
            share_code=guide.share_code,
            status=guide.status,
        )

    async def get_shared_guide(self, share_code: str) -> GuideDetailItem:
        """通过公开分享码免登录读取已发布的旅游攻略只读详情。"""
        stmt = select(TravelGuide).where(
            TravelGuide.share_code == share_code.strip(),
            TravelGuide.status == "published",
            TravelGuide.deleted_at.is_(None),
        )
        guide = (await self.db.execute(stmt)).scalar_one_or_none()
        if guide is None:
            raise AppException(
                code=ErrorCode.GUIDE_NOT_FOUND,
                message="该攻略分享链接已失效或已转为私密草稿",
                http_status=404,
            )
        return await self._to_detail(guide)

    async def list_guides(
        self,
        user_id: int,
        *,
        city: str | None = None,
        status: str | None = None,
        source_type: str | None = None,
        q: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PageData[GuideSummaryItem]:
        """分页查询个人旅游攻略列表。"""
        stmt = select(TravelGuide).where(
            TravelGuide.user_id == user_id,
            TravelGuide.deleted_at.is_(None),
        )
        if city and city.strip():
            catalog = find_city_in_catalog(city)
            target_city = catalog.city if catalog and city.strip() in catalog.aliases else city.strip()
            stmt = stmt.where(TravelGuide.city == target_city)
        if status and status.strip():
            stmt = stmt.where(TravelGuide.status == status.strip())
        if source_type and source_type.strip():
            stmt = stmt.where(TravelGuide.source_type == source_type.strip())
        if q and q.strip():
            keyword = f"%{escape_like(q.strip())}%"
            stmt = stmt.where(
                or_(
                    TravelGuide.title.like(keyword, escape="\\"),
                    TravelGuide.city.like(keyword, escape="\\"),
                    TravelGuide.summary.like(keyword, escape="\\"),
                    TravelGuide.content.like(keyword, escape="\\"),
                )
            )

        stmt = stmt.order_by(TravelGuide.updated_at.desc(), TravelGuide.id.desc())
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = int((await self.db.execute(count_stmt)).scalar_one() or 0)

        rows = list(
            (await self.db.execute(stmt.offset((page - 1) * page_size).limit(page_size)))
            .scalars()
            .all()
        )
        return PageData[GuideSummaryItem](
            items=[self._to_summary(r) for r in rows],
            page=page,
            page_size=page_size,
            total=total,
            has_more=(page * page_size) < total,
        )

    async def get_guide_detail(self, user_id: int, guide_id: int) -> GuideDetailItem:
        """获取单篇攻略完整详情。"""
        guide = await self._get_owned_guide(user_id, guide_id)
        return await self._to_detail(guide)

    async def update_guide(
        self,
        user_id: int,
        guide_id: int,
        payload: UpdateGuideRequest,
    ) -> GuideDetailItem:
        """编辑旅游攻略、关联插图或切换发布/草稿状态。"""
        guide = await self._get_owned_guide(user_id, guide_id)
        fields_set = payload.model_fields_set

        if "city" in fields_set and payload.city is not None:
            catalog = find_city_in_catalog(payload.city)
            guide.city = catalog.city if catalog and payload.city in catalog.aliases else payload.city
            if "province" not in fields_set and catalog is not None:
                guide.province = catalog.province
        if "province" in fields_set:
            guide.province = payload.province
        if "title" in fields_set and payload.title is not None:
            guide.title = payload.title
        if "summary" in fields_set:
            guide.summary = payload.summary
        if "content" in fields_set and payload.content is not None:
            guide.content = payload.content
        if "days" in fields_set:
            guide.days = payload.days
        if "budget" in fields_set:
            guide.budget = payload.budget
        if "companion_type" in fields_set:
            guide.companion_type = payload.companion_type
        if "tags" in fields_set:
            guide.tags_json = payload.tags
        if "highlights" in fields_set:
            guide.highlights_json = payload.highlights
        if "cover_key" in fields_set:
            guide.cover_key = assert_user_owned_media_key(user_id, payload.cover_key)
        if "photo_ids" in fields_set:
            guide.photo_ids_json = await self._sanitize_owned_photo_ids(user_id, payload.photo_ids)
        if "status" in fields_set and payload.status is not None:
            guide.status = payload.status

        await self.db.commit()
        await self.db.refresh(guide)
        return await self._to_detail(guide)

    async def delete_guide(self, user_id: int, guide_id: int) -> DeleteGuideResponse:
        """软删除个人旅游攻略。"""
        guide = await self._get_owned_guide(user_id, guide_id)
        guide.deleted_at = _utcnow_naive()
        await self.db.commit()
        return DeleteGuideResponse(deleted_guide_id=guide.id)

    async def _get_owned_guide(self, user_id: int, guide_id: int) -> TravelGuide:
        stmt = select(TravelGuide).where(
            TravelGuide.id == guide_id,
            TravelGuide.user_id == user_id,
            TravelGuide.deleted_at.is_(None),
        )
        guide = (await self.db.execute(stmt)).scalar_one_or_none()
        if guide is None:
            raise AppException(
                code=ErrorCode.GUIDE_NOT_FOUND,
                message="旅游攻略不存在或已删除",
                http_status=404,
            )
        return guide
