from dataclasses import dataclass
import re
from typing import Dict, List


LOCAL_KEYWORDS = (
    "переименуй",
    "rename",
    "добавь тест",
    "add test",
    "комментарий",
    "comment",
    "мелкая правка",
    "small change",
    "format",
    "формат",
)

API_KEYWORDS = (
    "архитектура",
    "architecture",
    "спроектируй",
    "design",
    "отрефактори",
    "refactor",
    "почему падает",
    "debug",
    "разберись",
    "investigate",
    "много файлов",
    "many files",
)


@dataclass(frozen=True)
class RouteDecision:
    route: str
    model: str
    reasons: List[str]
    signals: Dict[str, int]


def decide_route(
    text: str,
    *,
    default_model: str,
    weak_model: str,
    privacy: str = "normal",
    file_count: int = 0,
    estimated_diff_lines: int = 0,
) -> RouteDecision:
    lowered = text.lower()
    words = re.findall(r"\w+", lowered)
    signals = {
        "chars": len(text),
        "words": len(words),
        "file_count": file_count,
        "estimated_diff_lines": estimated_diff_lines,
    }
    reasons: List[str] = []

    if privacy == "private":
        reasons.append("privacy=private forces local route")
        return RouteDecision("local", default_model, reasons, signals)

    if any(keyword in lowered for keyword in API_KEYWORDS):
        reasons.append("task keyword suggests complex work")

    if file_count > 3:
        reasons.append("more than 3 touched files")

    if estimated_diff_lines > 200:
        reasons.append("estimated diff is over 200 lines")

    if signals["words"] > 180:
        reasons.append("long request")

    if reasons:
        # Пока API-провайдеры не подключены, оставляем dry-run рекомендацию.
        return RouteDecision("api_recommended", default_model, reasons, signals)

    if any(keyword in lowered for keyword in LOCAL_KEYWORDS):
        reasons.append("task keyword is suitable for local model")
    elif file_count <= 1 and estimated_diff_lines < 50:
        reasons.append("small measured scope")
    else:
        reasons.append("default local route")

    model = weak_model if signals["words"] < 20 and "?" not in text else default_model
    return RouteDecision("local", model, reasons, signals)

