"""Adult library guide with per-account preferences. Never forward raw chat text."""

from collections import deque
import json
import logging
import os
import re
import time
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field, StrictBool, StringConstraints, field_validator

from .accounts import Input, current, database
from .tracker import CATALOG

router = APIRouter(prefix="/api/chat")
logger = logging.getLogger("uvicorn.error.motive.chat")
# Each pattern names a public topic. Never send captured text to the provider.
TOPICS = {
    "seated": (r"seat\w*|sitting|sit down|chair|knee extensions?", ["extension"]),
    "squatting": (r"squats?|squatting|stand up|standing up|stairs?", ["squat"]),
    "side leg raise": (
        r"(?:side|lateral) leg|leg raises?|hips?|balance|abduction",
        ["legraise-left", "legraise-right"],
    ),
    "knee": (r"knees?|quads?|thighs?", ["extension", "squat"]),
    "legs": (
        r"legs?|lower body",
        ["squat", "extension", "legraise-left", "legraise-right"],
    ),
    "core": (
        r"core|trunk|waist|torso|side bends?|bending sideways|lower back",
        ["bend"],
    ),
    "overhead reach": (
        r"overhead|reach\w* up|high shelves|shelf|above my head",
        ["overhead", "press"],
    ),
    "shoulder press": (r"press(?:es|ing)?", ["press"]),
    "arm raise": (r"lateral|arm raises?|raise my arms|out to the side", ["lateral"]),
    "shoulders": (r"shoulders?|reach\w*|upper body", ["lateral", "overhead", "press"]),
    "wide curl": (r"wide(?: arm)? curls?", ["widecurl"]),
    "standing": (r"standing|on my feet", ["squat", "lateral", "bend"]),
    "arms": (
        r"arms?|elbows?|biceps?|curls?|curling|lifting",
        ["curl", "widecurl", "lateral"],
    ),
}
LIBRARY = {
    k: v["name"]
    for k, v in CATALOG.items()
    if k != "legraise" and not v.get("archived")
}
URGENT = re.compile(
    r"chest (?:pain|pressure|tightness)|pain in (?:my |the )?chest|heart attack|can't breathe|trouble breathing|shortness of breath|passed out|emergency"
)
HEALTH = re.compile(
    r"\b(?:pain\w*|hur\w*t\w*|injur\w*|aches?|aching|sore\w*|symptoms?|discomfort|swoll\w*|swell\w*|"
    r"stiff\w*|surg\w*|operat\w*|fractur\w*|broken|tear|torn|sprain\w*|strain\w*|numb\w*|"
    r"dizz\w*|weak\w*|tingl\w*|arthritis|stroke|diagnos\w*|treat\w*|medic\w*|pregnan\w*|"
    r"recover\w*|heal\w*|safe|prescri\w*|condition|disease|rehab\w*|tendon\w*|sprained|"
    r"dislocat\w*|paraly\w*|cramp\w*|spasm\w*|osteo\w*|sciatica|bleed\w*|inflam\w*|"
    r"(?:can't|cannot|unable to) (?:lift|bend|raise|stand|move|walk|reach))\b"
)
requests = deque()


class ChatProfile(Input):
    age: Literal["", "18–24", "25–34", "35–44", "45–54", "55–64", "65+"] = ""
    gender: Literal["", "Woman", "Man", "Nonbinary", "Another gender"] = ""
    adult: StrictBool
    gemini: StrictBool = False
    share: StrictBool = False


class ChatRequest(Input):
    message: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)
    ]
    previous: list[str] = Field(default_factory=list, max_length=2)

    @field_validator("previous")
    @classmethod
    def known_ids(cls, value):
        if any(k not in LIBRARY for k in value):
            raise ValueError("Unknown exercise")
        return value


class Matches(Input):
    message: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=320)
    ]
    exercises: list[str] = Field(min_length=1, max_length=2)


def setting(name):
    value = os.getenv(name, "").strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1].strip()
    return value


def api_key():
    return setting("GEMINI_API_KEY")


def paid_service():
    return os.getenv("GEMINI_PAID_SERVICE") == "1"


def saved_profile(user=Depends(current)):
    with database() as db:
        row = db.execute(
            "SELECT data FROM chat_profiles WHERE owner=?", (user["id"],)
        ).fetchone()
    return ChatProfile.model_validate_json(row["data"]) if row else None


@router.get("")
def status(profile=Depends(saved_profile)):
    return {"configured": bool(api_key()), "paid": paid_service(), "profile": profile}


@router.put("/profile")
def save_profile(profile: ChatProfile, user=Depends(current)):
    if not profile.adult:
        raise HTTPException(403, "This guide is for adults aged 18 and over.")
    if profile.share and not (profile.gemini and paid_service() and api_key()):
        raise HTTPException(422, "Profile sharing is unavailable.")
    with database() as db:
        db.execute(
            """INSERT INTO chat_profiles(owner,data) VALUES(?,?)
                      ON CONFLICT(owner) DO UPDATE SET data=excluded.data""",
            (user["id"], profile.model_dump_json()),
        )
    return profile


@router.delete("/profile")
def forget_profile(user=Depends(current)):
    with database() as db:
        db.execute("DELETE FROM chat_profiles WHERE owner=?", (user["id"],))
    return {"ok": True}


def check_quota(user_id):
    # Single-process demo. Bound paid requests even across multiple accounts.
    now = time.monotonic()
    while requests and requests[0][0] <= now - 60:
        requests.popleft()
    if len(requests) >= 90 or sum(uid == user_id for _, uid in requests) >= 10:
        raise HTTPException(429, "Please wait a minute before asking Gemini again.")
    requests.append((now, user_id))


def steps_for(key):
    exercise = CATALOG[key]
    side = exercise.get("fixedSide", "selected")
    return [description.replace("{side}", side) for _, description in exercise["steps"]]


class ModelError(ValueError):
    pass


async def suggest(topics, choices, profile):
    model = (setting("GEMINI_MODEL") or "gemini-3.1-flash-lite").removeprefix("models/")
    if not re.fullmatch(r"gemini-[a-zA-Z0-9.-]+", model):
        raise ModelError("Invalid model")
    catalog = {k: {"name": LIBRARY[k], "movement": steps_for(k)[1]} for k in choices}
    context = {"topics": topics, "catalog": catalog}
    if profile.share and paid_service():
        context["preferences"] = {
            key: value
            for key, value in profile.model_dump(include={"age", "gender"}).items()
            if value
        }
    schema = {
        "type": "object",
        "properties": {
            "message": {"type": "string"},
            "exercises": {
                "type": "array",
                "items": {"type": "string", "enum": choices},
                "minItems": 1,
                "maxItems": min(2, len(choices)),
            },
        },
        "required": ["message", "exercises"],
    }
    payload = {
        "systemInstruction": {
            "parts": [
                {
                    "text": (
                        "You are Motive's adult movement library guide. Choose one or two distinct exercise IDs "
                        "that best illustrate the requested topics. In under 250 characters, explain what moves "
                        "in those previews in plain English. Only describe the catalog. No medical advice, "
                        "claims of benefit or suitability, training plans, dosage, links or formatting. "
                        "Do not use digits. Never mention demographic details or infer abilities from them."
                    )
                }
            ]
        },
        "contents": [
            {
                "role": "user",
                "parts": [{"text": json.dumps(context)}],
            }
        ],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseJsonSchema": schema,
        },
    }
    async with httpx.AsyncClient(timeout=12) as client:
        response = await client.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"x-goog-api-key": api_key()},
            json=payload,
        )
        response.raise_for_status()
        parts = response.json()["candidates"][0]["content"]["parts"]
        answer = Matches.model_validate_json(
            "".join(p["text"] for p in parts if not p.get("thought"))
        )
    if (
        not set(answer.exercises) <= set(choices)
        or len(set(answer.exercises)) != len(answer.exercises)
        or HEALTH.search(answer.message.lower())
        or re.search(r"https?:|[0-9]", answer.message)
    ):
        raise ValueError("Unexpected suggestion")
    return answer


def reply(message, exercises=(), source="guide"):
    return {"message": message, "exercises": list(exercises), "source": source}


def provider_issue(error):
    # Return only app-defined categories. Provider responses may contain sensitive data.
    if isinstance(error, ModelError):
        return "model"
    if isinstance(error, httpx.HTTPStatusError):
        status = error.response.status_code
        if status == 400:
            try:
                details = error.response.json()["error"]["details"]
                if isinstance(details, list) and any(
                    isinstance(item, dict) and item.get("reason") == "API_KEY_INVALID"
                    for item in details
                ):
                    return "key"
            except (ValueError, KeyError, TypeError):
                pass
            return "request"
        return {401: "key", 403: "permission", 404: "model", 429: "quota"}.get(
            status, "provider"
        )
    if isinstance(error, httpx.TimeoutException):
        return "timeout"
    if isinstance(error, httpx.HTTPError):
        return "network"
    return "response"


@router.post("")
async def chat(
    data: ChatRequest, user=Depends(current), profile=Depends(saved_profile)
):
    if not profile or not profile.adult:
        raise HTTPException(403, "Open chat settings and save your preferences first.")
    query = " ".join(
        data.message.casefold().replace("’", "'").replace("-", " ").split()
    )
    if URGENT.search(query):
        return reply(
            "If this is happening now and could be an emergency, stop exercising and contact local emergency services immediately. This chat cannot assess symptoms."
        )
    if HEALTH.search(query):
        return reply(
            "I’m sorry you’re dealing with this. I can’t assess symptoms or choose treatment. Ask a qualified clinician which movements are appropriate before exercising. I can help find a preview by name."
        )
    if re.search(r"\b(camera|webcam|frame|framing|tracking|scan)\b", query):
        return reply(
            "Turn on Full-body view before starting the webcam. Center yourself with space above your head and below your feet. For squats or seated extensions, turn sideways. You can also try the rear camera in Session settings."
        )
    if re.search(r"\b(reps?|repetitions?|counter|counting)\b", query):
        return reply(
            "Wait for Camera ready, reach the target shown in the guide, then return to the starting position. Open “Why didn’t that rep count?” for the last missed movement."
        )
    topics = [
        t
        for t, (pattern, _) in TOPICS.items()
        if re.search(r"\b(?:" + pattern + r")\b", query)
    ]
    previous = data.previous
    other = re.search(r"\b(other|another|instead|else|different|more)\b", query)
    explain = re.search(r"\b(how|explain|describe|steps)\b", query)
    named = [k for k, name in LIBRARY.items() if name.lower() in query]
    if explain and (named or (previous and not topics)):
        options = named or previous
        k = options[-1] if "second" in query else options[0]
        return reply(f"{LIBRARY[k]} — " + " ".join(steps_for(k)), [k])
    if not topics and previous and (other or re.search(r"\b(left|right)\b", query)):
        topics = [
            t for t, (_, ids) in TOPICS.items() if set(ids).intersection(previous)
        ]
    if not topics and re.search(
        r"\b(?:exercises?|workouts?|movements?|previews?)\b", query
    ):
        topics = ["exercise library"]
        choices = list(LIBRARY)
    elif not topics:
        prompt = reply(
            "What would you like to explore? Tell me a movement or body area, such as reaching overhead, seated leg movements, arms or core. I can also explain camera setup and rep counting."
        )
        return {**prompt, "explore": True}
    else:
        choices = list(dict.fromkeys(k for topic in topics for k in TOPICS[topic][1]))
    if named and not other:
        choices = named
    elif "seated" in topics:
        choices = ["extension"]
    elif "side leg raise" in topics:
        choices = TOPICS["side leg raise"][1]
        sides = set(re.findall(r"\b(left|right)\b", query))
        if len(sides) == 1:
            choices = ["legraise-" + sides.pop()]
    if other:
        choices = [k for k in choices if k not in previous]
    if not choices:
        return reply(
            "That covers the available previews for this movement. Which other area would you like to explore?"
        )
    fallback = reply(
        "Here’s what I found in the library. Preview a movement to see the steps and camera angle.",
        choices[:2],
        "library",
    )
    if profile.gemini and api_key():
        check_quota(user["id"])
        try:
            result = await suggest(topics, choices, profile)
            return reply(result.message, result.exercises, "gemini")
        except (
            httpx.HTTPError,
            ValueError,
            IndexError,
            KeyError,
            TypeError,
            AttributeError,
        ) as error:
            issue = provider_issue(error)
            status = (
                error.response.status_code
                if isinstance(error, httpx.HTTPStatusError)
                else None
            )
            logger.warning("Gemini fallback reason=%s http_status=%s", issue, status)
            fallback.update(source="fallback", issue=issue)
    return fallback
