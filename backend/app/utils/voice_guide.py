"""语音写攻略智能结构化解析工具（无重复本地规则引擎 + 可选 OpenAI 兼容 LLM 润色）。"""

import json
import logging
import re
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import settings
from app.utils.city_catalog import CityCatalogItem, find_city_in_catalog, match_city_in_text

logger = logging.getLogger(__name__)

_CN_DIGIT_MAP: dict[str, int] = {
    "一": 1,
    "二": 2,
    "两": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
    "十": 10,
}

_TAG_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("美食", ("火锅", "小吃", "美食", "好吃", "餐厅", "早茶", "咖啡", "夜市", "牛肉面", "烧烤", "吃")),
    ("风景", ("风景", "日出", "日落", "海边", "湖", "山", "雪", "公园", "古镇", "草原")),
    ("人文", ("博物馆", "古迹", "故宫", "寺庙", "书院", "历史", "美术馆", "胡同", "教堂")),
    ("慢游", ("慢游", "喝茶", "发呆", "citywalk", "散步", "咖啡馆", "放松")),
    ("拍照", ("拍照", "出片", "机位", "打卡", "夜景")),
    ("避坑", ("避坑", "注意", "千万别", "踩雷", "排队", "预约", "防晒")),
    ("自驾", ("自驾", "开车", "公路", "租车")),
    ("亲子", ("亲子", "带娃", "孩子", "熊猫", "乐园")),
)

_COMPANION_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("solo", ("独自", "一个人", "独行")),
    ("couple", ("情侣", "对象", "男朋友", "女朋友", "老公", "老婆", "蜜月")),
    ("family", ("家人", "爸妈", "父母", "亲子", "带娃", "小孩")),
    ("friends", ("朋友", "闺蜜", "兄弟", "同学", "结伴")),
    ("group", ("跟团", "团建", "旅行团")),
)

_FOOD_HINT_WORDS = ("吃", "火锅", "小吃", "美食", "早茶", "茶社", "咖啡", "面", "夜市", "海鲜", "烧烤", "烤鸭", "奶茶")
_TIP_HINT_WORDS = ("避坑", "建议", "注意", "预约", "提前", "一定要", "不要", "千万别", "早点", "防晒", "带伞", "排队", "提醒")
_ITINERARY_HINT_RE = re.compile(
    r"第[一二三四五六七八九十\d]天|Day\s*\d|早上|上午|中午|下午|傍晚|晚上|清晨|去了|逛了|打卡|出发",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ParsedVoiceGuide:
    """语音口述解析后的结构化攻略草稿。"""

    city: str
    province: str | None
    title: str
    summary: str
    content: str
    days: int | None
    budget: int | None
    companion_type: str | None
    tags: list[str]
    highlights: list[str]
    ai_enhanced: bool = False


def _parse_cn_int(token: str) -> int | None:
    if token in _CN_DIGIT_MAP:
        return _CN_DIGIT_MAP[token]
    if token.startswith("十") and len(token) == 2 and token[1] in _CN_DIGIT_MAP:
        return 10 + _CN_DIGIT_MAP[token[1]]
    if token.endswith("十") and len(token) == 2 and token[0] in _CN_DIGIT_MAP:
        return _CN_DIGIT_MAP[token[0]] * 10
    return None


def _extract_days(text: str) -> int | None:
    # 1. 优先匹配非序数词的明确天数（排除“第1天”“第一天”）
    match_num = re.search(r"(?<!第)(\d{1,2})\s*(?:天|日)", text)
    if match_num:
        days = int(match_num.group(1))
        if 1 <= days <= 60:
            return days

    match_cn = re.search(r"(?<!第)(十[一二三四五六七八九]|[一二两三四五六七八九十])\s*(?:天|日)", text)
    if match_cn:
        val = _parse_cn_int(match_cn.group(1))
        if val and 1 <= val <= 60:
            return val

    # 2. 若仅提到“第一天...第三天”或“Day 1...Day 3”，取最大序数作为行程天数
    ordinals: list[int] = []
    for m in re.finditer(r"第(\d{1,2})\s*(?:天|日)|Day\s*(\d{1,2})", text, flags=re.IGNORECASE):
        raw = m.group(1) or m.group(2)
        if raw and 1 <= int(raw) <= 60:
            ordinals.append(int(raw))
    for m in re.finditer(r"第(十[一二三四五六七八九]|[一二两三四五六七八九十])\s*(?:天|日)", text):
        val = _parse_cn_int(m.group(1))
        if val and 1 <= val <= 60:
            ordinals.append(val)
    return max(ordinals) if ordinals else None


MAX_EXTRACTED_BUDGET = 1_000_000
MAX_GENERATED_GUIDE_CONTENT_CHARS = 18_000
_NON_BUDGET_SUFFIX = r"(?!\s*(?:天|日|晚|夜|点|小时|分钟|分|秒|公里|米|km|KM|人|次|岁|年|月|号|张|篇|个))"


def _extract_budget(text: str) -> int | None:
    match_k = re.search(
        r"(?:预算|人均|花了|花费|大约|大概)[^\d一二两三四五六七八九十]{0,4}(\d{1,4}(?:\.\d{1,2})?)\s*千",
        text,
    )
    if match_k:
        value = int(float(match_k.group(1)) * 1000)
        return min(MAX_EXTRACTED_BUDGET, max(0, value))

    match_cn_k = re.search(
        r"(?:预算|人均|花了|花费|大约|大概)[^\d一二两三四五六七八九十]{0,4}([一二两三四五六七八九])\s*千(?:([一二两三四五六七八九])百?)?",
        text,
    )
    if match_cn_k:
        thousands = _CN_DIGIT_MAP.get(match_cn_k.group(1), 0)
        hundreds = _CN_DIGIT_MAP.get(match_cn_k.group(2), 0) if match_cn_k.group(2) else 0
        return min(MAX_EXTRACTED_BUDGET, thousands * 1000 + hundreds * 100)

    match_num = re.search(
        rf"(?:预算|人均|花了|花费|消费|大约|大概)[^\d]{{0,4}}(\d{{2,7}}){_NON_BUDGET_SUFFIX}\s*(?:元|块钱|块|rmb|RMB)?",
        text,
    )
    if match_num:
        return min(MAX_EXTRACTED_BUDGET, max(0, int(match_num.group(1))))

    match_unit = re.search(r"(\d{3,7})\s*(?:元|块钱|块)", text)
    if match_unit:
        return min(MAX_EXTRACTED_BUDGET, max(0, int(match_unit.group(1))))
    return None


def _extract_companion_type(text: str) -> str | None:
    for code, keywords in _COMPANION_RULES:
        if any(kw in text for kw in keywords):
            return code
    return None


def _extract_tags(text: str) -> list[str]:
    lowered = text.lower()
    tags: list[str] = []
    for tag, keywords in _TAG_KEYWORDS:
        if any(kw in lowered for kw in keywords):
            tags.append(tag)
    return tags[:6]


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"[。！？!?；;\n]+", text)
    return [p.strip(" ，,、") for p in parts if p.strip(" ，,、")]


def parse_voice_transcript(
    transcript: str,
    *,
    city_hint: str | None = None,
    province_hint: str | None = None,
    title_hint: str | None = None,
    days_hint: int | None = None,
    budget_hint: int | None = None,
    companion_hint: str | None = None,
) -> ParsedVoiceGuide:
    """将口语化旅行语音转写稿智能整理为去重分栏的结构化 Markdown 旅游攻略。"""
    cleaned = re.sub(r"\s+", " ", transcript).strip()
    catalog_city: CityCatalogItem | None = find_city_in_catalog(city_hint) or match_city_in_text(cleaned)

    city = city_hint.strip() if city_hint and city_hint.strip() else (catalog_city.city if catalog_city else "未指定城市")
    if catalog_city and (not (city_hint and city_hint.strip()) or city in catalog_city.aliases):
        city = catalog_city.city

    province = (
        province_hint.strip()
        if province_hint and province_hint.strip()
        else (catalog_city.province if catalog_city else None)
    )

    days = days_hint if days_hint is not None else _extract_days(cleaned)
    budget = budget_hint if budget_hint is not None else _extract_budget(cleaned)
    companion_type = companion_hint or _extract_companion_type(cleaned)
    tags = _extract_tags(cleaned)

    sentences = _split_sentences(cleaned)
    itinerary_lines: list[str] = []
    food_lines: list[str] = []
    tip_lines: list[str] = []

    # 互斥优先归类，避免同一句话在行程/美食/避坑三个板块重复刷屏
    for sent in sentences:
        has_itinerary = bool(_ITINERARY_HINT_RE.search(sent))
        is_tip = any(w in sent for w in _TIP_HINT_WORDS)
        is_food = any(w in sent for w in _FOOD_HINT_WORDS)

        if is_tip and not has_itinerary:
            tip_lines.append(sent)
        elif has_itinerary:
            itinerary_lines.append(sent)
            # 若包含明确餐厅/美食词但未归为纯行程，仅提炼子句避免整句重复
            if is_food and len(food_lines) < 5:
                sub_clauses = [c.strip() for c in re.split(r"[，,]", sent) if any(w in c for w in _FOOD_HINT_WORDS)]
                for sc in sub_clauses:
                    if sc and sc not in food_lines and sc != sent:
                        food_lines.append(sc)
            if is_tip and len(tip_lines) < 5:
                sub_tips = [c.strip() for c in re.split(r"[，,]", sent) if any(w in c for w in _TIP_HINT_WORDS)]
                for st in sub_tips:
                    if st and st not in tip_lines and st != sent:
                        tip_lines.append(st)
        elif is_food:
            food_lines.append(sent)
        else:
            itinerary_lines.append(sent)

    if not itinerary_lines and sentences:
        itinerary_lines = [s for s in sentences[:3] if s not in tip_lines] or sentences[:2]

    highlights: list[str] = []
    for sent in [*tip_lines, *food_lines, *itinerary_lines]:
        snippet = sent[:48] + ("..." if len(sent) > 48 else "")
        if snippet not in highlights:
            highlights.append(snippet)
        if len(highlights) >= 5:
            break

    # 生成标题
    if title_hint and title_hint.strip():
        title = title_hint.strip()[:100]
    else:
        theme = tags[0] if tags else "旅行"
        days_part = f"{days}日" if days else ""
        title = f"{city}{days_part}{theme}语音攻略"[:100]

    # 生成摘要
    summary_parts: list[str] = [f"目的地：{city}"]
    if days:
        summary_parts.append(f"行程 {days} 天")
    if budget is not None:
        summary_parts.append(f"人均约 {budget} 元")
    if tags:
        summary_parts.append(f"关键词：{' / '.join(tags[:3])}")
    summary = "，".join(summary_parts) + "。"
    if sentences:
        extra = sentences[0]
        if len(summary) + len(extra) <= 290:
            summary = f"{summary} {extra}"
    summary = summary[:300]

    # 组装结构化 Markdown 正文
    md_sections: list[str] = [f"# {title}", "", "## 行程概览"]
    md_sections.append(f"- **目的地**：{f'{province} · {city}' if province else city}")
    if days:
        md_sections.append(f"- **建议天数**：{days} 天")
    if budget is not None:
        md_sections.append(f"- **参考预算**：约 ¥{budget} / 人")
    if tags:
        md_sections.append(f"- **主题标签**：{'、'.join(tags)}")

    if itinerary_lines:
        md_sections.extend(["", "## 行程与体验动线"])
        for line in itinerary_lines:
            md_sections.append(f"- {line}")

    if food_lines:
        md_sections.extend(["", "## 美食打卡清单"])
        for line in food_lines:
            md_sections.append(f"- {line}")

    if tip_lines:
        md_sections.extend(["", "## 实用贴士与避坑提醒"])
        for line in tip_lines:
            md_sections.append(f"- {line}")

    md_sections.extend(["", "## 语音口述原稿", f"> {cleaned}"])
    content = "\n".join(md_sections)
    if len(content) > MAX_GENERATED_GUIDE_CONTENT_CHARS:
        content = content[:MAX_GENERATED_GUIDE_CONTENT_CHARS].rstrip() + "\n\n（内容较长已自动截断）"

    return ParsedVoiceGuide(
        city=city,
        province=province,
        title=title,
        summary=summary,
        content=content,
        days=days,
        budget=budget,
        companion_type=companion_type,
        tags=tags,
        highlights=highlights,
        ai_enhanced=False,
    )


def _parse_llm_json_object(raw_content: str) -> dict[str, Any]:
    """容错解析大模型返回的 JSON（兼容 Markdown 代码块包裹及偶发单元素数组返回）。"""
    text = raw_content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text).strip()
    parsed = json.loads(text)
    if isinstance(parsed, list) and parsed and isinstance(parsed[0], dict):
        return parsed[0]
    if isinstance(parsed, dict):
        return parsed
    raise ValueError(f"Expected JSON object from LLM, got {type(parsed).__name__}")


async def parse_voice_transcript_with_ai(
    transcript: str,
    *,
    city_hint: str | None = None,
    province_hint: str | None = None,
    title_hint: str | None = None,
    days_hint: int | None = None,
    budget_hint: int | None = None,
    companion_hint: str | None = None,
    use_ai_polish: bool = True,
) -> ParsedVoiceGuide:
    """优先调用配置的 OpenAI 兼容 LLM 润色攻略；未配置 Key 或调用失败时自动降级为本地引擎。"""
    baseline = parse_voice_transcript(
        transcript,
        city_hint=city_hint,
        province_hint=province_hint,
        title_hint=title_hint,
        days_hint=days_hint,
        budget_hint=budget_hint,
        companion_hint=companion_hint,
    )
    if not use_ai_polish or not settings.LLM_API_KEY:
        return baseline

    system_prompt = (
        "你是「出发鸭」资深旅行攻略编辑。请将用户的旅途语音口述整理成高质量、真实接地气的中文旅行攻略，严格输出单个 JSON 对象（不要输出数组），包含键：\n"
        'title (<=40字吸引人标题), city (标准城市名), province (省份名或null), summary (<=150字摘要), '
        'days (整数或null), budget (人均整数元或null), companion_type (solo/couple/friends/family/group或null), '
        'tags (最多6个短标签数组), highlights (3-5条精炼亮点或避坑短句数组), '
        'content (结构化 Markdown 正文，包含 ## 行程动线(按Day1/Day2分段)、## 美食红黑榜、## 实用避坑贴士，不要重复赘述)。'
    )
    user_prompt = f"用户口述原稿：\n{transcript[:4000]}"
    url = f"{settings.LLM_BASE_URL.rstrip('/')}/chat/completions"

    req_body: dict[str, Any] = {
        "model": settings.LLM_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.4,
        "response_format": {"type": "json_object"},
    }
    # 针对默认开启深度思考的通义/阿里云百炼模型关闭思考模式，避免结构化生成超时
    if "qwen" in settings.LLM_MODEL.lower() or "aliyuncs.com" in settings.LLM_BASE_URL.lower():
        req_body["enable_thinking"] = False

    try:
        async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT_SECONDS) as client:
            resp = await client.post(
                url,
                headers={
                    "Authorization": f"Bearer {settings.LLM_API_KEY}",
                    "Content-Type": "application/json",
                },
                json=req_body,
            )
            resp.raise_for_status()
            data: dict[str, Any] = resp.json()
            raw_content = data["choices"][0]["message"]["content"]
            parsed_json = _parse_llm_json_object(raw_content)

        ai_title = str(title_hint or parsed_json.get("title") or baseline.title).strip()[:100]
        raw_ai_city = str(city_hint or parsed_json.get("city") or baseline.city).strip()[:50]
        ai_catalog = find_city_in_catalog(raw_ai_city)
        ai_city = ai_catalog.city if ai_catalog and raw_ai_city in ai_catalog.aliases else raw_ai_city
        ai_province = (
            province_hint
            or (ai_catalog.province if ai_catalog else None)
            or (str(parsed_json["province"]).strip()[:50] if parsed_json.get("province") else None)
            or baseline.province
        )
        ai_summary = str(parsed_json.get("summary") or baseline.summary).strip()[:300]
        ai_content = str(parsed_json.get("content") or baseline.content).strip()[:MAX_GENERATED_GUIDE_CONTENT_CHARS]
        raw_days = parsed_json.get("days")
        ai_days = days_hint if days_hint is not None else (
            int(raw_days)
            if isinstance(raw_days, int) and not isinstance(raw_days, bool) and 1 <= raw_days <= 60
            else baseline.days
        )
        raw_budget = parsed_json.get("budget")
        ai_budget = budget_hint if budget_hint is not None else (
            min(MAX_EXTRACTED_BUDGET, max(0, int(raw_budget)))
            if isinstance(raw_budget, (int, float)) and not isinstance(raw_budget, bool)
            else baseline.budget
        )
        raw_comp = parsed_json.get("companion_type")
        ai_comp = companion_hint or (
            raw_comp if raw_comp in {"solo", "couple", "friends", "family", "group"} else baseline.companion_type
        )
        raw_tags = parsed_json.get("tags")
        ai_tags = (
            [str(t).strip()[:20] for t in raw_tags if str(t).strip()][:6]
            if isinstance(raw_tags, list)
            else []
        ) or baseline.tags
        raw_highlights = parsed_json.get("highlights")
        ai_highlights = (
            [str(h).strip()[:80] for h in raw_highlights if str(h).strip()][:5]
            if isinstance(raw_highlights, list)
            else []
        ) or baseline.highlights

        return ParsedVoiceGuide(
            city=ai_city,
            province=ai_province,
            title=ai_title,
            summary=ai_summary,
            content=ai_content,
            days=ai_days,
            budget=ai_budget,
            companion_type=ai_comp,
            tags=ai_tags,
            highlights=ai_highlights,
            ai_enhanced=True,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("LLM guide polish unavailable, falling back to local parser (%s)", type(exc).__name__)
        return baseline
