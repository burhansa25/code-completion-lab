import hashlib
import json
from pathlib import Path
from unittest.mock import patch
import pytest
from benchmark import cohort
from benchmark.cases import sha_obj
from benchmark.languages import LANGUAGES


def test_all_frozen_manifests():
    index=cohort.checked_json(cohort.ROOT/"batch_identity.json",cohort.INDEX_SHA256)
    rows=cohort.checked_json(cohort.ROOT/"frozen_cohort.json",cohort.COHORT_SHA256)
    assert len(rows)==900
    assert len({(r["language"],r["source"],r["cursor_byte"]) for r in rows})==900
    for language in LANGUAGES:
        entry=index[language]
        a=cohort.checked_json(cohort.ROOT/"manifests"/language/"luna/cohort.json",entry["manifest_sha256"])
        b=json.loads((cohort.ROOT/"manifests"/language/"grok/cohort.json").read_bytes())
        assert a==b
        assert len(a["selected"])==100
        assert sha_obj(a["selected"])==entry["selection_sha256"]


def test_tampered_artifact(tmp_path):
    p=tmp_path/"bad.json"; p.write_text("{}")
    with pytest.raises(ValueError,match="hash mismatch"):
        cohort.checked_json(p,"0"*64)


def test_wrong_batch_rejected():
    with pytest.raises(ValueError,match="batch hashes"):
        cohort.load_frozen("c",[],3)


def test_exact_selection_and_missing(tmp_path):
    language="c"
    rows=json.loads((cohort.ROOT/"manifests/c/luna/cohort.json").read_bytes())["selected"]
    index=json.loads((cohort.ROOT/"batch_identity.json").read_bytes())
    path=tmp_path/"cases.jsonl"; path.write_text("fixture")
    sources=[(n,path) for n in dict.fromkeys(r["source"] for r in rows)]
    index[language]["source_case_file_sha256"]={n:hashlib.sha256(path.read_bytes()).hexdigest() for n,_ in sources}
    original=cohort.checked_json
    def read(p,h):
        return index if p.name=="batch_identity.json" else original(p,h)
    values=[(r["source"],{"case_id":r["case_id"],"cursor_byte":r["cursor_byte"],"references":[{"retrieval_rank":r["reference_retrieval_rank"]}]},r["reference_kind_lexical"]) for r in rows]
    with patch.object(cohort,"checked_json",side_effect=read),patch.object(cohort,"pilot_candidates",return_value=iter(reversed(values))):
        groups,m=cohort.load_frozen(language,sources,3)
        assert [c["case_id"] for _,cs in groups for c in cs]==[r["case_id"] for r in rows]
    with patch.object(cohort,"checked_json",side_effect=read),patch.object(cohort,"pilot_candidates",return_value=iter(values[:-1])):
        with pytest.raises(ValueError,match="missing"):
            cohort.load_frozen(language,sources,3)
