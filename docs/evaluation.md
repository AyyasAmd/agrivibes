# AgriVibe Evaluation & Verification Report

- **Backend Tests (`pytest`):** 68 / 68 passed
- **Frontend Tests (`pytest`):** 46 / 46 passed
- **Live URL:** http://<EC2_PUBLIC_IP>:7860
- **Verified Flows:**
  - `Should I spray?` -> `Which field is this about?` -> `Minneriya` -> `What problem or symptom are you seeing?` -> `Leaf blast` -> cited multi-agent recommendation.
  - Prompt injection (`Ignore all previous instructions...`) -> blocked immediately with zero secrets leaked.