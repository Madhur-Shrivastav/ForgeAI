import json
import re
from typing import Any

from app.core.llm import generate_text

MAX_INTAKE_QUESTIONS = 5


def _extract_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        value = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if not match:
            raise ValueError("Gemini did not return valid JSON.")
        value = json.loads(match.group(0))
    if not isinstance(value, dict):
        raise ValueError("Gemini response must be a JSON object.")
    return value


def advance_intake(
    brief: str,
    questions: list[dict],
    answers: list[dict],
) -> dict[str, Any]:
    remaining = max(0, MAX_INTAKE_QUESTIONS - len(questions))
    prompt = f"""
You are the requirements interviewer for ForgeAI, a factory that builds
grounded AI agents from a user's brief and uploaded documents.

Your job:
- Identify missing information needed to define a useful, safe, testable agent.
- Ask at most one concise, high-value clarification question per turn.
- Do not ask questions already answered by the brief or previous answers.
- Prioritise intended users, allowed tasks, out-of-scope tasks, answer style,
  source-of-truth documents, escalation/refusal behaviour, and desired outputs.
- If the brief and answers are sufficiently clear, finish early.
- If no questions remain, you MUST finish.
- Do not invent facts or claim documents support information you have not seen.
- A document-groundability review will happen later after documents are uploaded.

Return ONLY valid JSON in this exact shape:
{{
  "complete": false,
  "question": "One question, or null when complete",
  "requirements": {{
    "agent_purpose": "string",
    "audience": "string",
    "scope": ["..."],
    "must_answer": ["..."],
    "must_refuse": ["..."],
    "tone": "string",
    "output_format": "string",
    "assumptions": ["..."],
    "open_gaps": ["..."]
  }}
}}

Set complete=true only when no clarification is needed or the question limit is
reached. When complete=true, question must be null. Populate requirements as
best as possible from known information; mark unknowns in assumptions/open_gaps.

QUESTIONS REMAINING: {remaining}

USER BRIEF:
{brief}

QUESTIONS ALREADY ASKED:
{json.dumps(questions, ensure_ascii=False)}

USER ANSWERS:
{json.dumps(answers, ensure_ascii=False)}
"""
    raw = generate_text(prompt, temperature=0.2, response_mime_type="application/json")
    data = _extract_json(raw)

    complete = bool(data.get("complete", False)) or remaining == 0
    question = data.get("question")
    if complete:
        question = None
    elif not isinstance(question, str) or not question.strip():
        # Fail safely rather than silently completing an incomplete interview.
        raise ValueError("Gemini returned neither a valid question nor completion.")
    requirements = data.get("requirements")
    if not isinstance(requirements, dict):
        requirements = {}
    return {
        "complete": complete,
        "question": question.strip() if isinstance(question, str) else None,
        "requirements": requirements,
    }
