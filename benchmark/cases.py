"""Transform frozen HJ cases into clearly identified, auditable RQ2 tasks.

Reference *structure* is included only in ideal_guidance; reference completion
text is retained for scoring but never used as prompt text. C prefixes are
computed from original source bytes, with integrity checks.
"""
import copy
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from .languages import LANGUAGES, label_for
from .mapping import convert_structure, load_mapping, file_hash


def hash_bytes(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def sha_obj(obj):
    return hash_bytes(canonical(obj).encode("utf-8"))


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as f:
        return [json.loads(s) for s in f if s.strip()]


def last_n_lines(prefix, n):
    """Include the cursor's partial line in the n line segments."""
    if n < 1:
        raise ValueError("n must be positive")
    return "\n".join(prefix.split("\n")[-n:])


def ranked_pool(case, top_k, *, database=None):
    """Recompute HJ's frequency aggregation; verify first 3 against source.

    No parser rerun. The database path and its hash originate in HJ preparation.
    Optional database is for offline audits that have already verified its bytes.
    """
    top = case.get("top_candidates") or []
    if top_k <= len(top) and database is None:
        return top[:top_k]
    provenance = case.get("provenance") or {}
    path = Path(provenance.get("database_path", ""))
    if not path.is_file():
        raise FileNotFoundError(f"Candidate DB required for Top-{top_k}: {path}")
    if database is None:
        raw = path.read_bytes()
        if hash_bytes(raw) != provenance.get("database_sha256"):
            raise ValueError(f"Candidate DB changed since preparation: {path}")
        database = json.loads(raw)
    db = database
    scores = Counter()
    for state in case.get("states") or []:
        for item in db.get(str(state), []):
            scores[item["key"]] += item["value"]
    pool = [{"structure": structure, "frequency": freq}
            for structure, freq in scores.most_common()]
    for idx, previous in enumerate(top):
        if idx >= len(pool) or previous["structure"] != pool[idx]["structure"] or previous["frequency"] != pool[idx]["frequency"]:
            raise ValueError(f"Candidate rank parity failure at {case.get('case_id')} index={idx}")
    if len(pool) != int(case.get("candidate_count", len(pool))):
        raise ValueError(f"Candidate count parity failure: {case.get('case_id')}")
    return pool[:top_k]


def fixed_prefix(prefix, budget, *, encoder=None):
    """Keep only the last N o200k_base tokens of code before the cursor."""
    if budget < 1:
        raise ValueError("Token budget must be positive")
    if encoder is None:
        try:
            import tiktoken
        except ImportError as exc:
            raise RuntimeError("Fixed context requires tiktoken; pip install -r requirements.txt") from exc
        encoder = tiktoken.get_encoding("o200k_base")
    ids = encoder.encode_ordinary(prefix) if hasattr(encoder, "encode_ordinary") else encoder.encode(prefix)
    if len(ids) <= budget:
        return prefix
    # o200k token boundaries can split UTF-8 characters; drop incomplete
    # leading bytes rather than silently inserting replacement characters.
    raw = b"".join(encoder.decode_tokens_bytes(ids[-budget:]))
    while raw:
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            if exc.start != 0:
                raise ValueError("Token suffix contains invalid UTF-8") from exc
            raw = raw[1:]
    return ""


def mapped_structure(case, raw, *, allow_unmapped=False):
    if case.get("mapping_policy") == "hj-manual-v1":
        automatic_path = case.get("token_mapping_path")
        manual_path = case.get("manual_mapping_path")
        for path_key, hash_key in ((automatic_path, "token_mapping_sha256"),
                                   (manual_path, "manual_mapping_sha256")):
            if path_key and file_hash(path_key) != case.get(hash_key):
                raise ValueError("Mapping provenance differs from preparation: " + path_key)
        readable, notices = convert_structure(raw, load_mapping(automatic_path), load_mapping(manual_path))
        unresolved = sorted({n["token"] for n in notices if n["status"] == "needs_review"})
        if unresolved:
            raise ValueError("Manual mapping review required: " + ", ".join(unresolved))
        return readable
    if case["language"] != "smallbasic":
        return raw
    mapping_path = case.get("token_mapping_path")
    if not mapping_path:
        if allow_unmapped:
            return raw
        raise ValueError("Small Basic mapped cases required (token_mapping_path missing)")
    path = Path(mapping_path)
    if not path.is_file():
        raise FileNotFoundError(f"Token mapping file not found: {path}")
    if hash_bytes(path.read_bytes()) != case.get("token_mapping_sha256"):
        raise ValueError("token_mapping.json differs from the mapped HJ cases")
    # Existing HJ token-mapper is kept as the frozen implementation.
    from benchmark.token_mapping import map_structure
    result, unknown = map_structure(raw, json.loads(path.read_text(encoding="utf-8")))
    if unknown:
        raise ValueError(f"Unresolved internal grammar tokens for {case['case_id']}: {unknown}")
    return result


def context_parts(case, mode, completion, *, token_budget=2048):
    prefix = case["prefix"]
    suffix = None
    language = case["language"]
    if language not in LANGUAGES:
        raise ValueError(f"Unsupported language: {language}")
    # Verify source before using any prefix (also for new languages).
    # Historical unit fixtures for Small Basic were in-memory-only. Real HJ
    # cases always include a source_path and are still integrity-checked.
    source_file = Path(case["source_path"]) if case.get("source_path") else None
    if source_file is None and language != "smallbasic":
        raise ValueError("source_path missing in prepared case")
    source = source_file.read_bytes() if source_file is not None else None
    if source is not None and hash_bytes(source) != case.get("source_sha256"):
        raise ValueError(f"source modified since HJ preparation: {source_file}")
    cursor = int(case["cursor_byte"])
    source_encoding = (case.get("provenance") or {}).get("source_encoding", "utf-8")
    if source_encoding not in {"utf-8", "cp1252"}:
        raise ValueError(f"Unsupported source encoding: {source_encoding}")
    if source is not None and not 0 <= cursor <= len(source):
        raise ValueError("Cursor outside source")
    if source is not None and source[:cursor].decode(source_encoding) != prefix:
        raise ValueError(f"Prefix at cursor differs from HJ preparation: {case['case_id']}")
    if mode == "last10" and language == "c":
        prefix = last_n_lines(prefix, 10)
    elif mode == "fixed":
        prefix = fixed_prefix(prefix, token_budget)
    elif mode == "full" or (language != "c" and mode == "last10"):
        # Legacy Small Basic with default last10 means full prefix.
        pass
    else:
        raise ValueError(f"Unknown context mode: {mode}")
    if completion == "infill":
        if language != "c":
            raise ValueError("Infill remains a C-only experimental mode")
        ref = case["references"][0]
        end = ref["end_byte_from_text"]
        if source[cursor:end] != ref["text"].encode(source_encoding):
            raise ValueError(f"Reference gap does not match source: {case['case_id']}")
        suffix = source[end:].decode(source_encoding)
    return prefix, suffix


def build_prompt(case, prefix, suffix, structure, *, profile, completion):
    language = case["language"]
    if profile == "lab":
        if language == "smallbasic":
            from .prompts import make_prompt
            return make_prompt(prefix, structure)
        if completion == "infill":
            # Same frozen C FIM template, moved out of the former provider runner.
            from .prompts import PREFIX_SUFFIX
            base = (PREFIX_SUFFIX + f"PREFIX START\n{prefix}\nPREFIX END\n\n"
                    f"SUFFIX START\n{suffix}\nSUFFIX END\n")
            return (base + f"\nRequired continuation structure:\n{structure}\n" if structure is not None
                    else base + "\nProvide the next natural code continuation.\n")
        base = ("Complete the following C code at the cursor.\n"
                "Return only the code to insert after the prefix. "
                "Do not repeat the prefix or include Markdown.\n\n"
                f"Code prefix:\n{prefix}\n")
        return (base + f"\nRequired continuation structure:\n{structure}\n" if structure is not None
                else base + "\nProvide the next natural code continuation.\n")
    if profile in {"fragment-v1", "fragment-v2"}:
        # Experimental protocol, frozen across all guidance arms.  The target
        # reference text, reference length, and retrieval rank are never used
        # to form the prompt.  Only the guidance arm adds a grammar structure.
        label = label_for(language)
        base = (
            f"You are a code-fragment completion engine for {label}.\n"
            "Continue the source code immediately after the cursor.\n"
            "Return ONE compact continuation fragment, not an entire example "
            "program or an explanation.\n"
            "Do not repeat any existing prefix. Do not output Markdown fences.\n"
            "Preserve source spelling, indentation, punctuation and language syntax.\n"
            "When there is insufficient context, choose a plausible short "
            "continuation; do not hallucinate an entire function.\n"
        )
        if language == "smallbasic":
            base += (
                "Grammar placeholders, when provided: ID denotes an identifier; "
                "NUM a number, STR a quoted string, Expr an expression, and "
                "Exprs an argument expression sequence. Instantiate placeholders "
                "as code, never print their names literally.\n"
            )
        base += f"\nPREFIX START\n{prefix}\nPREFIX END\n"
        if structure is None:
            return base + "\nContinue once at the cursor. Output only the fragment.\n"
        return (base + "\nTARGET GRAMMAR STRUCTURE:\n" + structure + "\n"
                "Instantiate exactly one continuation matching this grammar "
                "structure, and stop when that fragment is complete.\n")
    if profile == "monir-style":
        # A clearly labeled adaptation, NOT a claim of byte-identical reproduction.
        label = label_for(language)
        target = structure if structure is not None else "next token or line"
        return (f"This is the incomplete {label} programming language code:\n{prefix}\n"
                f"'{target}'\nComplete the '{target}' part of the code in the {label} programming language. "
                f"Just show your answer in place of '{target}'.\n")
    raise ValueError(f"Unknown profile: {profile}")


def eligible(case, top_k):
    return (case.get("status") == "prepared" and len(case.get("references") or []) == 1
            and len(case.get("top_candidates") or []) >= 3
            and int(case.get("candidate_count", 0)) >= top_k)


def prepare_case(original, *, top_k=3, context="last10", completion="prefix",
                 profile="lab", ideal_repetitions=3, token_budget=2048):
    adaptive = profile == "fragment-v2" and top_k == 20
    if not eligible(original, 3 if adaptive else top_k):
        raise ValueError(f"Ineligible case: {original.get('case_id')}")
    case = copy.deepcopy(original)
    prefix, suffix = context_parts(case, context, completion, token_budget=token_budget)
    effective_k = min(top_k, int(case["candidate_count"])) if adaptive else top_k
    pool = ranked_pool(case, effective_k)
    if len(pool) != effective_k:
        raise ValueError("Incomplete ranked pool")
    if adaptive:
        case["requested_top_k"] = top_k
        case["effective_top_k"] = effective_k
    old_top = case["top_candidates"]
    if case["language"] == "smallbasic" or case.get("mapping_policy") == "hj-manual-v1":
        for idx, item in enumerate(pool):
            if idx < len(old_top) and "readable_structure" in old_top[idx] and not adaptive:
                item["readable_structure"] = old_top[idx]["readable_structure"]
            else:
                item["readable_structure"] = mapped_structure(case, item["structure"])
    skipped = []
    if adaptive:
        for rank, item in enumerate(pool, 1):
            if not item.get("readable_structure", item["structure"]).strip():
                if rank <= 3 or item["structure"].strip():
                    raise ValueError(f"Unsafe blank retrieved guidance at rank {rank}: {case['case_id']}; review required")
                skipped.append(rank)
        case["skipped_guidance"] = [{"rank": r, "reason": "raw_empty_structure"} for r in skipped]
        case["planned_guided_ranks"] = [r for r in range(1, effective_k + 1) if r not in skipped]
    reference = case["references"][0]
    ideal = mapped_structure(case, reference["structure"])
    if not ideal.strip():
        raise ValueError(f"Blank ideal structure: {case['case_id']}")
    items = [("without_guidance", None, 3)]
    items += [(f"guided_rank_{i}", x.get("readable_structure", x["structure"]), 1)
              for i, x in enumerate(pool, 1) if i not in skipped]
    items.append(("ideal_guidance", ideal, ideal_repetitions))
    conditions = []
    for name, structure, repetitions in items:
        prompt = build_prompt(case, prefix, suffix, structure, profile=profile, completion=completion)
        # The reference text is a secret target. It must never be in the *ideal
        # structure*; a code prefix may legitimately contain text seen earlier.
        conditions.append({"condition": name, "prompt": prompt, "structure": structure,
                           "repetitions": repetitions, "oracle_reference_structure": name == "ideal_guidance"})
    case["candidate_pool"] = pool  # preserve `top_candidates` for legacy parity
    case["conditions"] = conditions
    context_label = context if case["language"] == "c" or context == "fixed" else "full"
    case["prompt_profile"] = f"v2_{profile}_{context_label}_{completion}"
    case["completion_mode"] = completion
    case["context_mode"] = context if case["language"] == "c" or context == "fixed" else "full"
    if context == "fixed":
        case["context_token_budget"] = token_budget
        case["context_tokenizer"] = "o200k_base"
    case["experiment_version"] = "v3-multilang-1" if profile == "fragment-v2" else ("v2-rq2-2" if profile == "fragment-v1" else "v2-rq2-1")
    if adaptive:
        case["experiment_version"] = "v6c-multilang-top20"
        case["prompt_profile"] += "_upto20"
    case["planned_api_requests"] = sum(x["repetitions"] for x in conditions)
    case["prompt_sha256"] = sha_obj([c["prompt"] for c in conditions])
    return case
