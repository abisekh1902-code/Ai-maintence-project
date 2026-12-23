from pathlib import Path
import re
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

KB_DIR = Path(__file__).resolve().parent / "knowledge_base"


def _load_chunks() -> list[dict[str, Any]]:
  chunks: list[dict[str, Any]] = []
  if not KB_DIR.exists():
    return chunks

  for path in sorted(KB_DIR.rglob("*")):
    if not (path.is_file() and path.suffix.lower() in {".md", ".txt"}):
      continue
    text = path.read_text(encoding="utf-8", errors="ignore").strip()
    if not text:
      continue

    parts = [p.strip() for p in re.split(r"\n(?=#+\s)|\n\s*\n", text) if p.strip()]
    for idx, part in enumerate(parts, start=1):
      chunks.append({
          "source": path.name,
          "chunk_id": f"{path.stem}#c{idx}",
          "content": part,
      })
  return chunks


def _build_query_and_flags(
    payload: dict[str, Any], prediction: dict[str, Any]
) -> tuple[str, list[str]]:
  air_t = float(payload.get("air_temperature_k", 0.0))
  proc_t = float(payload.get("process_temperature_k", 0.0))
  rpm = float(payload.get("rotational_speed_rpm", 0.0))
  torque = float(payload.get("torque_nm", 0.0))
  wear = float(payload.get("tool_wear_min", 0.0))

  flags: list[str] = []
  hints: list[str] = []

  temp_gap = proc_t - air_t
  if temp_gap < 8.0:
    flags.append(f"Narrow thermal gap ({temp_gap:.1f} K)")
    hints.append("overheat thermal coolant heat exchanger")

  if torque >= 55.0 and rpm <= 1400.0:
    flags.append(f"High torque ({torque} Nm) at low RPM ({rpm})")
    hints.append("torque rotational speed jam overload spindle")

  if wear >= 180.0:
    flags.append(f"High tool wear ({wear} min)")
    hints.append("tool wear replacement insert inspection")

  query = (
      f"failure={prediction.get('predicted_failure')} "
      f"prob={prediction.get('failure_probability')} "
      f"air_temp={air_t} process_temp={proc_t} rpm={rpm} "
      f"torque={torque} tool_wear={wear} " + " ".join(hints)
  )
  return query, flags


def retrieve_guidance(
    payload: dict[str, Any], prediction: dict[str, Any], top_k: int = 2
) -> dict[str, Any]:
  chunks = _load_chunks()
  query, flags = _build_query_and_flags(payload, prediction)
  is_failure = int(prediction.get("predicted_failure", 0)) == 1

  if not chunks:
    return {
        "summary": (
            "No SOP files found in knowledge_base/; add .md or .txt docs."
        ),
        "risk_factors": flags,
        "recommended_actions": [
            "Add maintenance SOPs to knowledge_base/ and re-run."
        ],
        "sources": [],
    }

  corpus = [c["content"] for c in chunks]
  vectorizer = TfidfVectorizer(stop_words="english")
  matrix = vectorizer.fit_transform(corpus + [query])
  scores = cosine_similarity(matrix[-1], matrix[:-1]).flatten()

  ranked = sorted(zip(scores, chunks), key=lambda x: x[0], reverse=True)[:top_k]

  sources = [
      {
          "source": chunk["source"],
          "chunk_id": chunk["chunk_id"],
          "score": round(float(score), 3),
          "excerpt": chunk["content"][:240],
      }
      for score, chunk in ranked
      if score > 0
  ]

  if is_failure:
    summary = "Failure risk detected — pause load and execute matched SOP checks."
    actions = [
        "Stop active batch and isolate machine power if abnormal noise/heat appears.",
        "Verify coolant flow, spindle jam/torque limits, and tool wear before restart.",
        "Log maintenance ticket with prediction ID and matched SOP references.",
    ]
  else:
    summary = (
        "Operating within normal failure threshold; continue routine SOP"
        " monitoring."
    )
    actions = (
        [f"Monitor flagged condition: {', '.join(flags)}."]
        if flags
        else ["No abnormal sensor flags; keep standard inspection schedule."]
    )

  return {
      "summary": summary,
      "risk_factors": flags,
      "recommended_actions": actions,
      "sources": sources,
  }