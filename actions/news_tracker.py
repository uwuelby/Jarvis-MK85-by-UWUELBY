from pathlib import Path
import json
from datetime import datetime
from actions.web_search import web_search as web_search_action

MODULE_DIR = Path(__file__).resolve().parent
NEWS_LOG = MODULE_DIR / "news_tracker_log.jsonl"
TOPICS_PATH = MODULE_DIR / "news_topics.json"
TOPICS_PATH.parent.mkdir(parents=True, exist_ok=True)


def _write_log(entry: dict) -> None:
    try:
        with open(NEWS_LOG, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _load_topics() -> list:
    try:
        if TOPICS_PATH.exists():
            data = json.loads(TOPICS_PATH.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
    except Exception:
        pass
    return []


def _save_topics(topics: list) -> None:
    try:
        TOPICS_PATH.write_text(json.dumps(topics, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def _format_topics(topics: list[str]) -> str:
    if not topics:
        return "No news topics are being tracked yet."
    return "Tracked news topics: " + ", ".join(topics)


def _build_search_query(topic: str, mode: str) -> str:
    if mode == "market":
        return f"{topic} market analysis and news"
    if mode == "predict":
        return f"Deep analysis and forecast of likely events for {topic} over the coming weeks"
    if mode == "trend":
        return f"Trend analysis and emerging themes for {topic}"
    return f"Latest news about {topic}"


def _build_topic_summary_query(topics: list[str]) -> str:
    joined = ", ".join(topics)
    return (
        f"Identify the most important emerging themes, risks, and likely near-term events "
        f"for these tracked topics: {joined}. Provide actionable insights and predictions."
    )


def news_tracker_action(parameters: dict | None = None, **kwargs) -> str:
    if not isinstance(parameters, dict):
        parameters = {}
    if kwargs:
        parameters = {**kwargs, **parameters}
    action = str(parameters.get("action", "status")).strip().lower()
    topic = str(parameters.get("topic", "")).strip()
    query = str(parameters.get("query", "")).strip()
    items = str(parameters.get("items", "")).strip()
    if action == "track":
        if not topic:
            return "Specify a topic to track."
        topics = _load_topics()
        if topic in topics:
            return f"Topic '{topic}' is already being tracked."
        topics.append(topic)
        _save_topics(topics)
        _write_log({"type": "track", "topic": topic, "timestamp": datetime.now().isoformat()})
        return f"Tracking news for: {topic}."

    if action == "untrack":
        if not topic:
            return "Specify a topic to stop tracking."
        topics = _load_topics()
        if topic not in topics:
            return f"Topic '{topic}' was not being tracked."
        topics = [t for t in topics if t != topic]
        _save_topics(topics)
        _write_log({"type": "untrack", "topic": topic, "timestamp": datetime.now().isoformat()})
        return f"Stopped tracking: {topic}."

    if action == "status":
        return _format_topics(_load_topics())

    if action in ("fetch", "news", "latest"):
        if not topic and not query:
            return "Provide a tracked topic or query to fetch news."
        target = topic or query
        search_query = _build_search_query(target, "news")
        result = web_search_action({"query": search_query, "mode": "search"})
        _write_log({"type": "fetch", "query": search_query, "result": result[:400], "timestamp": datetime.now().isoformat()})
        return result

    if action == "market":
        if not topic and not query and not items:
            return "Provide a market theme, stock, or query to analyze."
        target = topic or query or items
        search_query = _build_search_query(target, "market")
        result = web_search_action({"query": search_query, "mode": "search"})
        _write_log({"type": "market", "query": search_query, "result": result[:400], "timestamp": datetime.now().isoformat()})
        return result

    if action == "analyze":
        if not topic and not query:
            return "Provide a topic or query for deep analysis."
        target = topic or query
        search_query = _build_search_query(target, "predict")
        result = web_search_action({"query": search_query, "mode": "search"})
        _write_log({"type": "analyze", "query": search_query, "result": result[:400], "timestamp": datetime.now().isoformat()})
        return result

    if action == "forecast":
        if not topic and not query:
            return "Provide a topic or query to forecast."
        target = topic or query
        search_query = _build_search_query(target, "predict")
        result = web_search_action({"query": search_query, "mode": "search"})
        _write_log({"type": "forecast", "query": search_query, "result": result[:400], "timestamp": datetime.now().isoformat()})
        return result

    if action == "trend":
        if not topic and not query:
            return "Provide a topic or query for trend analysis."
        target = topic or query
        search_query = _build_search_query(target, "trend")
        result = web_search_action({"query": search_query, "mode": "search"})
        _write_log({"type": "trend", "query": search_query, "result": result[:400], "timestamp": datetime.now().isoformat()})
        return result

    if action == "trend_summary":
        topics = _load_topics()
        if not topics:
            return "No tracked topics available for trend summary."
        search_query = _build_topic_summary_query(topics)
        result = web_search_action({"query": search_query, "mode": "search"})
        _write_log({"type": "trend_summary", "query": search_query, "result": result[:400], "timestamp": datetime.now().isoformat()})
        return result

    if action == "summarize":
        if not query:
            return "Provide news text or a summary prompt to summarize."
        result = web_search_action({"query": f"Summarize the following news topic: {query}", "mode": "search"})
        _write_log({"type": "summarize", "query": query, "result": result[:400], "timestamp": datetime.now().isoformat()})
        return result

    return "Unknown news_tracker action. Use track, untrack, status, fetch, market, summarize, analyze, forecast, trend, or trend_summary."
