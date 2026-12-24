"""Optional live smoke test for the NVIDIA NIM judge + answer paths.

Requires NVIDIA_API_KEY in .env (see .env.example). Without a key the
pipeline runs on heuristic judges instead — use the offline tests:
    python -m unittest discover -s tests -v
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agentic_rag.config import Config
from agentic_rag.llm import LLMOutputError, NIMBrain


def main() -> int:
    cfg = Config()
    if not cfg.nim_api_key:
        print("NVIDIA_API_KEY is not set — skipping live NIM smoke test.")
        print("Offline mode is fine: python -m unittest discover -s tests -v")
        return 0
    print(f"answer model: {cfg.nim_model}  thinking: {cfg.nim_enable_thinking}")
    print(f"judge model : {cfg.nim_judge_model or '(same as answer)'}")
    brain = NIMBrain(cfg)

    start = time.time()
    try:
        data = brain._complete_json(
            "You are a test judge. Return ONLY a JSON object.",
            'Return {"status": "pass", "confidence": 0.95, "reason": "smoke ok"}.',
            model=brain.judge_model, thinking=False,
        )
        print(f"JUDGE path OK in {time.time() - start:.1f}s:", data)
    except LLMOutputError as exc:
        print("JUDGE FAILED:", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
