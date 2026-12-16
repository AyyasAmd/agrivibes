from api.models import Finding, Source, Turn


def test_a_finding_with_no_data_is_not_ok():
    assert Finding(summary="Timed out.", data={}).ok is False
    assert Finding(summary="46 mm.", data={"rainfall_mm": 46.0}).ok is True


def test_a_knowledge_finding_knows_whether_the_guides_cover_the_question():
    assert Finding(summary="Not covered.", data={
                   "found": False}).covered is False
    # only knowledge sets "found"
    assert Finding(summary="Weather.", data={
                   "rainfall_mm": 46.0}).covered is True


def test_a_turn_knows_its_field_and_every_source_it_cited():
    passage = Source(id="cg-06-3", source="CG-06.pdf", page=3, text="")
    turn = Turn(
        message="Should I spray?",
        answer="Wait.",
        tools_called=[],
        requirements={"field_id": "SL-PADDY-MINNERIYA"},
        findings={"knowledge": Finding(
            summary="Wait.", data={"found": True}, sources=[passage])},
    )
    assert turn.field_id == "SL-PADDY-MINNERIYA" and turn.sources == [passage]
    assert Turn(message="Hi", answer="Hello.",
                tools_called=[]).field_id is None


def test_clarification_status_is_backwards_compatible():
    from api.models import ChatReply

    clarification = ChatReply(
        message="Should I spray?",
        answer="Which field is this about?",
        status="needs_clarification",
        tools_called=[],
        thread_id="thread-1",
    )
    answered = ChatReply(
        message="What causes leaf blast?",
        answer="A fungal pathogen.",
        tools_called=[],
        thread_id="thread-1",
    )

    assert clarification.status == "needs_clarification"
    assert answered.status == "answered"
