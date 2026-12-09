"""Pre-demo check: call a running API with the judges' demo flow and report PASS/FAIL per step.

    python scripts/demo_check.py                              # http://127.0.0.1:8000/api/v1
    python scripts/demo_check.py --base http://localhost:8080/api/v1   # through the Docker nginx

Standard library only, so it runs anywhere Python 3.9+ is available. Exit code 0 = every required check passed.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request

DEMO_QUERY = "टमाटर की पत्तियों पर काले धब्बे आ गए हैं, क्या करूँ?"
WARM_LIMIT_S = 5.0


def call(base: str, path: str, body: dict | None = None, timeout: float = 120) -> tuple[int, dict, float]:
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(base + path, data=data, method="GET" if body is None else "POST",
                                     headers={"Content-Type": "application/json"})
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, json.loads(response.read()), time.perf_counter() - started
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read() or b"{}"), time.perf_counter() - started


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default="http://127.0.0.1:8000/api/v1")
    args = parser.parse_args(argv)
    base = args.base.rstrip("/")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    failures = 0

    def report(ok: bool, name: str, detail: str, required: bool = True) -> None:
        nonlocal failures
        failures += (not ok) and required
        mark = "PASS" if ok else ("FAIL" if required else "WARN")
        print(f"[{mark}] {name}: {detail}")

    try:
        status, health, _ = call(base, "/health")
    except (urllib.error.URLError, OSError) as exc:
        print(f"[FAIL] API not reachable at {base}: {exc}")
        return 1
    real = [m for m, mock in health["mock_modules"].items() if not mock]
    report(status == 200, "health", f"version {health['version']}, real modules: {', '.join(real) or 'none'}")
    report("chat" in real, "chat is real", "USE_MOCK=false" if "chat" in real else
           "chat is in mock mode; set USE_MOCK=false for the real pipeline", required=False)

    status, reply, first = call(base, "/chat", {"message": DEMO_QUERY})
    if status != 200:
        report(False, "demo chat", f"HTTP {status}: {reply.get('detail')}")
        return 1
    _, _, warm = call(base, "/chat", {"message": DEMO_QUERY})
    entities = {(e["text"], e["label"]) for e in reply["entities"]}
    report(reply["route"] == "retrieval" and not reply["fallback"], "route",
           f"{reply['route']} (fallback={reply['fallback']}); if fallback, build the intent/retrieval artifacts")
    report(reply["intent"] == "disease", "intent", f"{reply['intent']} ({reply['intent_confidence']:.2f})")
    report(reply["confidence"] >= 0.5, "answer confidence", f"{reply['confidence']:.2f} (threshold 0.5)")
    report(any(label == "CROP" and text == "टमाटर" for text, label in entities), "entities",
           ", ".join(f"{t}/{label}" for t, label in sorted(entities)) or "none")
    report(bool(reply["sources"]), "source badge", ", ".join(s["name"] for s in reply["sources"]) or "none")
    report(bool(reply["disclaimer"]) and reply["disclaimer"] in reply["reply_hi"], "safety note", "appended to reply")
    report(any(f["action"] == "open_mandi" for f in reply["follow_ups"]), "mandi hand-off chip",
           ", ".join(f["text"] for f in reply["follow_ups"]), required=False)
    report(warm <= WARM_LIMIT_S, "warm latency", f"first {first:.1f} s, second {warm:.2f} s "
           "(set WARM_MODELS=true to pre-load at startup)", required=False)
    print("\nReply shown to the judges:\n" + reply["reply_hi"])

    status, price, _ = call(base, "/mandi/price", {"crop": "टमाटर", "days": 7})
    report(status == 200, "mandi tomato", f"data_mode={price.get('data_mode')}" if status == 200 else str(price),
           required=False)
    status, evaluation, _ = call(base, "/evaluation/summary", {"include_examples": False})
    report(status == 200, "evaluation", f"{evaluation.get('available_modules')}/6 modules measured"
           if status == 200 else str(evaluation), required=False)

    print(f"\n{'READY' if failures == 0 else f'{failures} required check(s) failed'}")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
