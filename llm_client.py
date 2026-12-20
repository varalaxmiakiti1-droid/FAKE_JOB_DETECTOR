"""Optional LLM explanation via any OpenAI-compatible chat-completions API.

Privacy: only STRUCTURED, redacted facts (classification, indicator titles, scores) are sent -
never the job description, emails, phone numbers or the user's identity. The LLM can only
write prose; it can never change the classification or score.
"""
import json
import logging
from typing import Any, Dict, Optional

import requests

import config
from utils.helpers import redact_pii

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are a careful job-scam screening assistant. Using ONLY the JSON facts provided, write 3-5 plain sentences "
    "explaining the result to a job seeker. Do not claim certainty or proof of fraud, do not invent facts, and "
    "remind them to verify the employer independently. Do not give legal advice."
)


def llm_available() -> bool:
    return bool(config.LLM_ENABLED and config.LLM_API_KEY and config.LLM_API_URL.startswith("https://"))


def generate_explanation(facts: Dict[str, Any]) -> Optional[str]:
    if not llm_available():
        return None
    safe_facts = json.loads(redact_pii(json.dumps(facts, ensure_ascii=False)))
    try:
        resp = requests.post(
            config.LLM_API_URL,
            headers={"Authorization": f"Bearer {config.LLM_API_KEY}", "Content-Type": "application/json"},
            json={"model": config.LLM_MODEL, "temperature": 0.2, "max_tokens": 300,
                  "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                               {"role": "user", "content": json.dumps(safe_facts, ensure_ascii=False)}]},
            timeout=config.LLM_TIMEOUT,
        )
        resp.raise_for_status()
        text = resp.json()["choices"][0]["message"]["content"].strip()
        return text[:1500] or None
    except Exception as exc:  # noqa: BLE001 - never let an LLM failure break the analysis
        logger.warning("LLM explanation unavailable (%s)", type(exc).__name__)  # never log keys / bodies
        return None
