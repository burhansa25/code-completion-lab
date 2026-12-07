"""Exact historical cohort loading; no resampling or API calls."""
import hashlib
import json
from pathlib import Path
from .cases import sha_obj
from .pilot import pilot_candidates
from .languages import LANGUAGES

ROOT = Path(__file__).resolve().parents[1] / "research/cohort"
INDEX_SHA256 = "18b05c698e9614bff1d9b04f662834bdfbcf029f1e31b60a81f062e4389b9fcd"
COHORT_SHA256 = "eb899d4129bb2c480728b44a9b363e652268511d8aa8e09315da919c44a822b3"


def checked_json(path, expected):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"Frozen artifact hash mismatch: {path}")
    return json.loads(raw)


def load_frozen(language, sources, top_k):
    """Match exact identity and metadata against validated prepared inputs."""
    index = checked_json(ROOT / "batch_identity.json", INDEX_SHA256)
    entry = index[language]
    all_rows = checked_json(ROOT / "frozen_cohort.json", COHORT_SHA256)
    manifest = checked_json(ROOT / "manifests" / language / "luna/cohort.json", entry["manifest_sha256"])
    selected = manifest["selected"]
    rows = [{k:v for k,v in row.items() if k not in {"language", "selection_order"}}
            for row in all_rows if row["language"] == language]
    if len(selected) != 100 or selected != rows or sha_obj(selected) != entry["selection_sha256"]:
        raise ValueError("Frozen selection mismatch")
    actual_hashes = {name: hashlib.sha256(Path(path).read_bytes()).hexdigest() for name,path in sources}
    if len(actual_hashes) != len(sources) or actual_hashes != entry["source_case_file_sha256"]:
        raise ValueError("Frozen prepared batch hashes differ from historical inputs")
    def key(name, case):
        return name, case["case_id"], int(case["cursor_byte"])
    wanted = {key(row["source"], row):row for row in selected}
    if len(wanted) != 100:
        raise ValueError("Duplicate frozen identity")
    names = {row["source"] for row in selected}
    found = {}
    for name, case, kind in pilot_candidates(language, [(n,p) for n,p in sources if n in names], top_k):
        ident = key(name,case)
        if ident not in wanted:
            continue
        row = wanted[ident]
        if ident in found or kind != row["reference_kind_lexical"] or case["references"][0].get("retrieval_rank") != row["reference_retrieval_rank"]:
            raise ValueError(f"Frozen case metadata mismatch: {ident}")
        found[ident] = case
    if set(found) != set(wanted):
        raise ValueError("Frozen selection missing or no longer eligible")
    if set(manifest["excluded_pilot_case_ids"]) & {r["case_id"] for r in selected}:
        raise ValueError("Frozen selection overlaps excluded pilot")
    groups = {}
    for row in selected:
        groups.setdefault(row["source"], []).append(found[key(row["source"],row)])
    order = [key(n,c) for n,cases in groups.items() for c in cases]
    if order != list(wanted):
        raise ValueError("Frozen group order mismatch")
    return list(groups.items()), manifest
