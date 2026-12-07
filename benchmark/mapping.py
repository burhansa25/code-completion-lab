"""Conservative HJ token mapping and manually reviewed overrides.

Overrides are supplementary. The candidate DB and raw ranking never change.
"""
import hashlib
import json
from pathlib import Path
import re
from benchmark.token_mapping import keyword_from_pattern

INTERNAL = re.compile(r"\b[A-Za-z_][A-Za-z_0-9]*_token\d+\b")


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_mapping(path):
    if not path:
        return {}
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def convert_token(token, automatic, manual):
    override = manual.get(token, {})
    if isinstance(override, str):
        raise ValueError("Manual override requires an explicit status: " + token)
    if override.get("status") == "verified":
        label = override.get("label")
        if not isinstance(label, str) or not label or any(ch in label for ch in "\r\n"):
            raise ValueError("Invalid manually verified label: " + token)
        return label, None
    info = automatic.get(token)
    if info:
        kind = info.get("type")
        value = info.get("content")
        if kind == "STRING" and isinstance(value, str):
            return "<CR>" if value in ("\n", "\r\n") else value, None
        if kind == "PATTERN" and isinstance(value, str):
            mapped = keyword_from_pattern(value)
            if mapped is not None:
                return mapped, "automatic_review"
    return token, "needs_review" if INTERNAL.fullmatch(token) else None


def convert_structure(structure, automatic, manual):
    # Preserve non-token grammar syntax; internal token names are boundaries.
    warnings = []
    def replace(match):
        token = match.group(0)
        mapped, status = convert_token(token, automatic, manual)
        if status:
            warnings.append({"token": token, "status": status})
        return mapped
    return INTERNAL.sub(replace, structure), warnings


def mapping_provenance(mapping_path=None, manual_path=None):
    return {
        "token_mapping_path": str(Path(mapping_path).resolve()) if mapping_path else None,
        "token_mapping_sha256": file_hash(mapping_path) if mapping_path and Path(mapping_path).is_file() else None,
        "manual_mapping_path": str(Path(manual_path).resolve()) if manual_path else None,
        "manual_mapping_sha256": file_hash(manual_path) if manual_path and Path(manual_path).is_file() else None,
    }
