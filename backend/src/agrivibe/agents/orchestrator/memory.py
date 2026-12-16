"""Central memory: what the orchestrator and the specialists share, and for how long.

- Context (`FarmerContext`): who is asking. The app passes it with every run. Agents read it
  and never change it.
- State (`AgriVibeState`): one conversation, saved per thread_id by the checkpointer.
  `messages` belong to the orchestrator alone. `requirements` and `findings` are the shared
  workflow state: specialist tools read the requirements and write their findings.
- Store: what outlives a conversation. Each farmer's field, under ("farmers", user_id).
"""

import re
from dataclasses import dataclass
from typing import Annotated, Any, NotRequired, TypedDict

from langchain.agents import AgentState
from langchain.agents.middleware import (
    AgentMiddleware,
    ModelRequest,
    dynamic_prompt,
    hook_config,
)
from langchain_core.messages import AIMessage, HumanMessage


@dataclass
class FarmerContext:
    """Who is asking. Passed with every run."""

    user_id: str


class Requirements(TypedDict):
    """What the orchestrator gathered from the farmer before calling a specialist."""

    field_id: str
    crop: str
    problem: str
    timeframe: str


class Finding(TypedDict):
    """One specialist's report: a summary to read, and the data it is based on."""

    summary: str
    # FieldSat's reply, or FieldOracle's found and citations; empty if it failed
    data: dict[str, Any]


def merge_findings(current: dict[str, Finding], update: dict[str, Finding]) -> dict[str, Finding]:
    """Combines the findings that specialists write.

    Specialists called in parallel finish in the same step, each under its own key, so
    their updates are merged instead of one replacing the other. An empty update clears
    the findings: the service sends one with every new message, so the evidence gathered
    for one question never leaks into the next.
    """
    if not update:
        return {}
    return current | update


class AgriVibeState(AgentState):
    """The orchestrator's state: its messages, plus the shared workflow state."""

    requirements: NotRequired[Requirements]
    findings: Annotated[dict[str, Finding], merge_findings]
    status: NotRequired[str]
    question_type: NotRequired[str]
    field_id: NotRequired[str]
    problem: NotRequired[str]
    awaiting_slot: NotRequired[str]
    clarification_count: NotRequired[int]


@dynamic_prompt
def remember_the_farm(request: ModelRequest[FarmerContext]) -> str:
    """Adds the farmer's saved field, from the store, to the orchestrator's system prompt.

    This runs before every model call, so a new conversation already knows the field the
    farmer talked about last time.
    """
    prompt = request.system_prompt or ""
    store = request.runtime.store
    # Without a store (the orchestrator was built without one) there is nothing to remember.
    saved = store.get(
        ("farmers", request.runtime.context.user_id), "farm") if store else None
    if saved is None:
        return prompt
    farm = saved.value
    return prompt + f"\n\nThis farmer's saved field is {farm['field_id']} ({farm['crop']}). Use it when they do not name a field."


class AskFirstMiddleware(AgentMiddleware):
    """Deterministically asks for missing decision or field-state slots before model/tool calls."""

    _VAGUE = re.compile(
        r"^(?:i don.?t know|not sure|maybe|unknown|vague|something|leaf)$", re.IGNORECASE)

    @staticmethod
    def classify(text: str) -> str:
        lowered = text.lower()
        if re.search(r"\b(what causes|what is|what are|recommended|recommendation|dose|rate|when is .* due|top dressing due)", lowered):
            return "knowledge"
        if re.search(r"\b(should|shoul|shoud|sould|when should|when to|harvest|irrigate|spray|apply|fertili[sz]e|urea|fungicide)\b", lowered):
            return "decision"
        if re.search(r"\b(stressed|stress|rain|rained|ndvi|healthy|growth|poor)\b", lowered):
            return "field_state"
        return "knowledge"

    @staticmethod
    def normalize_field(text: str) -> tuple[str | None, str]:
        lowered = text.lower()
        if "minneriya" in lowered:
            return "SL-PADDY-MINNERIYA", "paddy"
        match = re.search(r"\b(SL-PADDY-[A-Z0-9-]+)\b", text, re.IGNORECASE)
        if match:
            return match.group(1).upper(), "paddy"
        return None, "paddy"

    @classmethod
    def meaningful(cls, text: str) -> bool:
        stripped = text.strip()
        return len(stripped) >= 3 and not cls._VAGUE.search(stripped.lower())

    def decide(self, state: AgentState, runtime) -> dict[str, Any] | None:
        humans = [message for message in state["messages"]
                  if isinstance(message, HumanMessage)]
        if not humans:
            return None

        text = humans[-1].text
        qtype = state.get("question_type")
        count = int(state.get("clarification_count", 0))
        awaiting = state.get("awaiting_slot")

        field_id = state.get("field_id")
        crop = "paddy"
        problem = state.get("problem")

        if state.get("status") == "answered" or not qtype:
            qtype = self.classify(text)
        if not field_id:
            explicit_field, explicit_crop = self.normalize_field(text)
            if explicit_field:
                field_id, crop = explicit_field, explicit_crop
        if not field_id:
            store = runtime.store if runtime else None
            context = runtime.context if runtime else None
            if store is not None and context is not None:
                saved = store.get(("farmers", context.user_id), "farm")
                if saved is not None:
                    field_id = saved.value.get("field_id")
                    crop = saved.value.get("crop", "paddy")

        if qtype == "knowledge":
            update: dict[str, Any] = {"status": "answered", "question_type": qtype,
                                      "field_id": field_id, "awaiting_slot": "", "clarification_count": count}
            if field_id:
                update["field_id"] = field_id
            return update

        if awaiting == "field":
            candidate, candidate_crop = self.normalize_field(text)
            if candidate:
                field_id, crop = candidate, candidate_crop
            if count >= 2:
                return self._proceed(qtype, field_id, crop, problem, count)
            awaiting = ""

        elif awaiting == "problem":
            if self.meaningful(text):
                problem = text.strip()
            if count >= 2:
                return self._proceed(qtype, field_id, crop, problem, count)
            awaiting = ""

        if count >= 2:
            return self._proceed(qtype, field_id, crop, problem, count)

        if not field_id:
            count += 1
            return {
                "status": "needs_clarification",
                "question_type": qtype,
                "field_id": field_id,
                "problem": problem,
                "awaiting_slot": "field",
                "clarification_count": count,
                "messages": [AIMessage(content="Which field is this about?")],
                "jump_to": "end",
            }

        if qtype == "decision" and not problem:
            action = re.search(
                r"\b(spray|fertili[sz]e|irrigate|harvest|apply urea|urea|fungicide)\b", text, re.IGNORECASE)
            if field_id and action and self.normalize_field(text)[0]:
                problem = action.group(1).lower()

        if qtype == "decision" and field_id and not problem:
            if count >= 2:
                return self._proceed(qtype, field_id, crop, problem, count)
            count += 1
            return {
                "status": "needs_clarification",
                "question_type": qtype,
                "field_id": field_id,
                "problem": problem,
                "awaiting_slot": "problem",
                "clarification_count": count,
                "messages": [AIMessage(content="What problem or symptom are you seeing?")],
                "jump_to": "end",
            }

        return self._proceed(qtype, field_id, crop, problem, count)

    def _proceed(self, qtype: str, field_id: str | None, crop: str, problem: str | None,
                 count: int) -> dict[str, Any]:
        update: dict[str, Any] = {
            "status": "answered",
            "question_type": qtype,
            "field_id": field_id,
            "problem": problem,
            "awaiting_slot": "",
            "clarification_count": count,
        }
        if field_id:
            update["requirements"] = Requirements(
                field_id=field_id,
                crop=crop,
                problem=problem or "the farmer's question",
                timeframe="now",
            )
        return update

    @hook_config(can_jump_to=["end"])
    def before_agent(self, state: AgentState, runtime) -> dict[str, Any] | None:
        return self.decide(state, runtime)

    @hook_config(can_jump_to=["end"])
    async def abefore_agent(self, state: AgentState, runtime) -> dict[str, Any] | None:
        return self.decide(state, runtime)
