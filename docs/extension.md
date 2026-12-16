# AgriVibe Extensions: Case 3 (Safety Net) & Case 5 (Ask First)

## Case 3: Safety Net
- Blocks prompt injections, system overrides, and secret exfiltration attempts at the input layer (`guardrails.py`, `chatting.py`) with zero tool calls.
- Refuses banned pesticides, off-label double dosing, and spraying right before harvest.

## Case 5: Ask First
- Checks whether an action query (e.g., "Should I spray?") has both `field_id` and `problem/symptom`.
- Asks concise follow-up questions (`needs_clarification`) before invoking specialist agents, while bypassing clarification for general knowledge questions.

- # AgriVibe — System Extensions & Production Roadmap

## 1. Completed Production Extensions
- **Cloud Containerization & Memory Hardening (AWS EC2):**
  - Deployed the 3-tier microservices stack (`fieldsat`, `backend`, `frontend`) on Ubuntu 26.04.1 LTS with a 4 GB swap partition to guarantee build and runtime stability on constrained cloud instances (`t3.micro`).
  - Configured Docker internal DNS (`http://fieldsat:8001/mcp`, `http://backend:8000`) and health-check dependency ordering (`depends_on: condition: service_healthy`) so services boot cleanly without race conditions.
- **Resilient Tool-Failure Handling:**
  - Extended agent synthesis prompts to surface per-source evidence tags (`(satellite)`, `(weather)`) and enforce safe abstention whenever external telemetry is unavailable.

## 2. Planned Technical Extensions
1. **Multi-Date Cloud-Free Sentinel-2 Fallback Window:**
   - Extend `get_satellite_analysis` in `fieldsat` to automatically widen the Copernicus search window from 7 days to 30 days with a `<20%` cloud-cover filter (`SCL` cloud mask) and cache the latest valid NDVI/NDWI composite per registered field polygon.
2. **Department of Agriculture (Sri Lanka) RAG Corpus Ingestion:**
   - Index official Sri Lankan paddy pest-management circulars (e.g., *Pyricularia oryzae* / Rice Leaf Blast thresholds and approved fungicide dosages) into Pinecone with metadata filtering by growth stage and district.
3. **HTTPS Reverse Proxy & Custom Domain:**
   - Place Nginx or Caddy with Let's Encrypt TLS in front of port `7860` and restrict AWS Security Group ingress rules to HTTPS (`443`) and trusted admin SSH (`22`).
4. **Offline / Low-Bandwidth Farmer Channel (WhatsApp / SMS Webhook):**
   - Expose the FastAPI `/chat` endpoint to a Twilio or Meta WhatsApp webhook so farmers in rural areas (e.g., Polonnaruwa / Minneriya) can query spray readiness over low-bandwidth messaging.
