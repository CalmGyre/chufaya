"""旅游攻略管理与语音写攻略模块请求与响应 Schema。"""

from typing import Literal

from pydantic import BaseModel, Field, field_validator
from pydantic_core import PydanticCustomError

from app.core.storage import validate_media_key_format


def _validate_optional_media_key(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    if not stripped:
        return None
    try:
        return validate_media_key_format(stripped)
    except ValueError as exc:
        raise PydanticCustomError("invalid_object_key", str(exc)) from exc

GuideStatus = Literal["draft", "published"]
GuideSourceType = Literal["manual", "voice"]
CompanionType = Literal["solo", "couple", "friends", "family", "group"]


def _clean_tag_list(value: list[str] | None, max_len: int = 20) -> list[str] | None:
    if value is None:
        return None
    cleaned: list[str] = []
    for item in value:
        text = item.strip()
        if text and text not in cleaned:
            cleaned.append(text[:max_len])
    return cleaned


class CreateGuideRequest(BaseModel):
    """手动创建旅游攻略请求体（POST /api/v1/guides）。"""

    title: str = Field(..., min_length=1, max_length=100, description="攻略标题")
    city: str = Field(..., min_length=1, max_length=50, description="目标城市")
    province: str | None = Field(default=None, max_length=50, description="目标省份")
    summary: str | None = Field(default=None, max_length=300, description="攻略摘要")
    content: str = Field(..., min_length=1, max_length=20000, description="攻略正文（Markdown）")
    days: int | None = Field(default=None, ge=1, le=60, description="行程天数")
    budget: int | None = Field(default=None, ge=0, le=1000000, description="人均预算（元）")
    companion_type: CompanionType | None = Field(default=None, description="同行方式")
    tags: list[str] | None = Field(default=None, max_length=10, description="攻略标签")
    highlights: list[str] | None = Field(default=None, max_length=10, description="核心亮点")
    cover_key: str | None = Field(default=None, max_length=255, description="封面图 Key")
    photo_ids: list[int] | None = Field(default=None, max_length=12, description="关联照片墙插图 ID 列表")
    status: GuideStatus = Field(default="draft", description="攻略状态：draft/published")

    @field_validator("title", "city", "content")
    @classmethod
    def reject_blank_required(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise PydanticCustomError("blank_text", "必填文本内容不能为空")
        return stripped

    @field_validator("province", "summary")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @field_validator("cover_key")
    @classmethod
    def validate_cover_key(cls, value: str | None) -> str | None:
        return _validate_optional_media_key(value)

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, value: list[str] | None) -> list[str] | None:
        return _clean_tag_list(value, max_len=20)

    @field_validator("highlights")
    @classmethod
    def validate_highlights(cls, value: list[str] | None) -> list[str] | None:
        return _clean_tag_list(value, max_len=80)


class UpdateGuideRequest(BaseModel):
    """编辑旅游攻略请求体（PATCH /api/v1/guides/{guide_id}）。"""

    title: str | None = Field(default=None, min_length=1, max_length=100)
    city: str | None = Field(default=None, min_length=1, max_length=50)
    province: str | None = Field(default=None, max_length=50)
    summary: str | None = Field(default=None, max_length=300)
    content: str | None = Field(default=None, min_length=1, max_length=20000)
    days: int | None = Field(default=None, ge=1, le=60)
    budget: int | None = Field(default=None, ge=0, le=1000000)
    companion_type: CompanionType | None = Field(default=None)
    tags: list[str] | None = Field(default=None, max_length=10)
    highlights: list[str] | None = Field(default=None, max_length=10)
    cover_key: str | None = Field(default=None, max_length=255)
    photo_ids: list[int] | None = Field(default=None, max_length=12)
    status: GuideStatus | None = Field(default=None)

    @field_validator("title", "city", "content")
    @classmethod
    def reject_blank_if_provided(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise PydanticCustomError("blank_text", "字段内容不能为空白")
        return stripped

    @field_validator("province", "summary")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @field_validator("cover_key")
    @classmethod
    def validate_cover_key(cls, value: str | None) -> str | None:
        return _validate_optional_media_key(value)

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, value: list[str] | None) -> list[str] | None:
        return _clean_tag_list(value, max_len=20)

    @field_validator("highlights")
    @classmethod
    def validate_highlights(cls, value: list[str] | None) -> list[str] | None:
        return _clean_tag_list(value, max_len=80)


class VoiceGuideRequest(BaseModel):
    """语音写攻略请求体（POST /api/v1/guides/voice）。"""

    transcript: str | None = Field(
        default=None,
        max_length=10000,
        description="语音转写文本（端侧 ASR 实时识别或转写稿）",
    )
    audio_key: str | None = Field(
        default=None,
        max_length=255,
        description="录音文件对象存储 Key（选填）",
    )
    duration_sec: int | None = Field(default=None, ge=1, le=600, description="录音时长（秒）")
    city: str | None = Field(default=None, max_length=50, description="目标城市（不传则自动从口述中提取）")
    province: str | None = Field(default=None, max_length=50, description="目标省份（选填）")
    title: str | None = Field(default=None, max_length=100, description="自定义标题（不传则自动生成）")
    days: int | None = Field(default=None, ge=1, le=60, description="行程天数（不传则自动提取）")
    budget: int | None = Field(default=None, ge=0, le=1000000, description="人均预算（不传则自动提取）")
    companion_type: CompanionType | None = Field(default=None, description="同行方式（不传则自动提取）")
    cover_key: str | None = Field(default=None, max_length=255, description="封面图 Key")
    photo_ids: list[int] | None = Field(default=None, max_length=12, description="关联照片墙插图 ID 列表")
    use_ai_polish: bool = Field(default=True, description="是否启用大模型 AI 智能润色（未配置 Key 时自动本地降级）")
    status: GuideStatus = Field(default="draft", description="生成后的初始状态")
    save_as_draft: bool = Field(default=True, description="是否直接落库保存（false 时仅返回结构化预览）")

    @field_validator("transcript", "city", "province", "title")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @field_validator("audio_key", "cover_key")
    @classmethod
    def validate_media_keys(cls, value: str | None) -> str | None:
        return _validate_optional_media_key(value)


class AppendVoiceSegmentRequest(BaseModel):
    """向已有攻略追加一段语音口述请求体（POST /api/v1/guides/{guide_id}/append-voice）。"""

    transcript: str = Field(..., min_length=1, max_length=5000, description="新增语音转写文本")
    audio_key: str | None = Field(default=None, max_length=255, description="新增录音文件 Key")
    duration_sec: int | None = Field(default=None, ge=1, le=600, description="新增录音时长（秒）")
    section_title: str | None = Field(default=None, max_length=50, description="追加段落小标题")

    @field_validator("transcript")
    @classmethod
    def reject_blank_transcript(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise PydanticCustomError("blank_transcript", "语音转写文本不能为空")
        return stripped

    @field_validator("section_title")
    @classmethod
    def strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @field_validator("audio_key")
    @classmethod
    def validate_audio_key(cls, value: str | None) -> str | None:
        return _validate_optional_media_key(value)


class GuideSummaryItem(BaseModel):
    """攻略列表项摘要。"""

    id: int
    province: str | None = None
    city: str
    title: str
    summary: str | None = None
    days: int | None = None
    budget: int | None = None
    companion_type: str | None = None
    tags: list[str] = Field(default_factory=list)
    cover_url: str | None = None
    source_type: str
    voice_duration_sec: int | None = None
    status: str
    created_at: str | None = None
    updated_at: str | None = None


class GuideAttachedPhoto(BaseModel):
    """攻略正文关联的照片墙插图。"""

    id: int
    title: str | None = None
    location_name: str | None = None
    image_url: str | None = None
    thumb_url: str | None = None


class GuideDetailItem(GuideSummaryItem):
    """攻略完整详情。"""

    content: str
    highlights: list[str] = Field(default_factory=list)
    voice_audio_url: str | None = None
    voice_transcript: str | None = None
    share_code: str | None = None
    photo_ids: list[int] = Field(default_factory=list)
    attached_photos: list[GuideAttachedPhoto] = Field(default_factory=list)


class VoiceGuidePreviewResponse(BaseModel):
    """语音写攻略响应载荷（落库时包含完整 guide，仅预览时 saved=False 且 guide_id=None）。"""

    saved: bool
    guide_id: int | None = None
    ai_enhanced: bool = False
    parsed: GuideDetailItem


class GuideShareResponse(BaseModel):
    """攻略公开只读分享短码响应。"""

    guide_id: int
    share_code: str
    status: str


class TranscribeAudioRequest(BaseModel):
    """云端语音转文字请求体（Base64 编码音频，跨端兼容 Uni-app）。"""

    audio_base64: str = Field(..., min_length=16, max_length=28_000_000, description="Base64 编码的录音音频数据")
    filename: str = Field(default="voice.webm", max_length=120)
    mime_type: str = Field(default="audio/webm", max_length=64)


class AudioTranscribeResponse(BaseModel):
    """云端语音转文字响应。"""

    transcript: str
    provider: str


class DeleteGuideResponse(BaseModel):
    """删除旅游攻略响应体。"""

    deleted_guide_id: int
