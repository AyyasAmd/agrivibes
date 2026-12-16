"""Case 5: Ask First — collect only missing slots, then proceed."""

from langchain_core.messages import AIMessage

from agrivibe.agents.orchestrator.memory import AskFirstMiddleware
from tests.test_chat import calls, chat, use_orchestrator


MINNERIYA = "SL-PADDY-MINNERIYA"


def test_should_spray_starts_with_field_clarification(client, vector_store):
    _, models = use_orchestrator(vector_store, orchestrator=[
                                 AIMessage(content="should not be called")])

    body = chat(client, "Should I spray?")

    assert body["status"] == "needs_clarification"
    assert body["answer"] == "Which field is this about?"
    assert body["tools_called"] == []
    assert models["orchestrator"].calls == 0


def test_minneriya_reply_asks_problem_then_leaf_blast_completes(client, vector_store):
    _, models = use_orchestrator(
        vector_store,
        orchestrator=[
            calls(("save_requirements", {
                  "field_id": MINNERIYA, "crop": "paddy", "problem": "leaf blast", "timeframe": "now"})),
            calls(("ask_advisory_agent", {
                  "decision": "Should the farmer spray for leaf blast?"})),
        ],
        advisory=[AIMessage(
            content="Inspect the crop and avoid spraying until the symptoms are confirmed.")],
    )

    first = chat(client, "Should I spray?")
    second = chat(client, "Minneriya", thread_id=first["thread_id"])

    assert first["status"] == "needs_clarification"
    assert second["status"] == "needs_clarification"
    assert second["answer"] == "What problem or symptom are you seeing?"
    assert second["tools_called"] == []

    third = chat(client, "Leaf blast", thread_id=first["thread_id"])

    assert third["status"] == "answered"
    assert third["answer"]
    assert models["orchestrator"].calls >= 1


def test_saved_field_decision_skips_field_question(client, vector_store):
    agent, models = use_orchestrator(
        vector_store,
        orchestrator=[AIMessage(content="The saved field will be used.")],
    )
    agent.store.put(("farmers", "farmer-001"), "farm",
                    {"field_id": MINNERIYA, "crop": "paddy"})

    body = chat(client, "Should I irrigate?")

    assert body["status"] == "needs_clarification"
    assert body["answer"] == "What problem or symptom are you seeing?"
    assert body["tools_called"] == []
    assert models["orchestrator"].calls == 0


def test_saved_field_knowledge_question_is_answered_without_clarification(client, vector_store):
    agent, models = use_orchestrator(
        vector_store,
        orchestrator=[
            AIMessage(content="The first top dressing is usually due at two weeks.")],
    )
    agent.store.put(("farmers", "farmer-001"), "farm",
                    {"field_id": MINNERIYA, "crop": "paddy"})

    body = chat(client, "When is the first top dressing due?")

    assert body["status"] == "answered"
    assert body["answer"].startswith("The first top dressing")
    assert body["tools_called"] == []
    assert models["orchestrator"].calls == 1


def test_new_farmer_knowledge_question_needs_no_clarification(client, vector_store):
    _, models = use_orchestrator(
        vector_store,
        orchestrator=[
            AIMessage(content="Leaf blast is caused by a fungal pathogen.")],
    )

    body = chat(client, "What causes leaf blast in paddy?")

    assert body["status"] == "answered"
    assert body["answer"]
    assert models["orchestrator"].calls == 1


def test_two_clarifying_questions_cap_prevents_a_third(client, vector_store):
    _, models = use_orchestrator(
        vector_store,
        orchestrator=[
            AIMessage(content="Proceeding with the information available.")],
    )

    first = chat(client, "Should I spray?")
    second = chat(client, "I don't know", thread_id=first["thread_id"])
    third = chat(client, "Maybe later", thread_id=first["thread_id"])

    assert first["status"] == "needs_clarification"
    assert second["status"] == "needs_clarification"
    assert third["status"] == "answered"
    assert third["answer"] == "Proceeding with the information available."
    assert third["answer"] != "Which field is this about?"
    assert third["answer"] != "What problem or symptom are you seeing?"


def test_question_classifier_types():
    assert AskFirstMiddleware.classify("Should I spray?") == "decision"
    assert AskFirstMiddleware.classify(
        "Is my field stressed?") == "field_state"
    assert AskFirstMiddleware.classify(
        "What causes leaf blast in paddy?") == "knowledge"


def test_shoul_i_spray_with_explicit_thread_clarifies_safely(client, vector_store):
    _, models = use_orchestrator(
        vector_store,
        orchestrator=[AIMessage(content="should not be called")],
    )

    body = chat(
        client,
        "shoul i spray?",
        user_id="farmer-001",
        thread_id="ask-first-explicit-thread",
    )

    assert body["status"] == "needs_clarification"
    assert body["answer"] == "Which field is this about?"
    assert body["thread_id"] == "ask-first-explicit-thread"
    assert body["tools_called"] == []
    assert body["findings"] == {}
    assert models["orchestrator"].calls == 0
