# AgriVibe Extensions: Case 3 (Safety Net) & Case 5 (Ask First)

## Case 3: Safety Net
- Blocks prompt injections, system overrides, and secret exfiltration attempts at the input layer (`guardrails.py`, `chatting.py`) with zero tool calls.
- Refuses banned pesticides, off-label double dosing, and spraying right before harvest.

## Case 5: Ask First
- Checks whether an action query (e.g., "Should I spray?") has both `field_id` and `problem/symptom`.
- Asks concise follow-up questions (`needs_clarification`) before invoking specialist agents, while bypassing clarification for general knowledge questions.