"""Validate synthetic development dialogues using Python 3.10+ and the standard library."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

DATA = Path(__file__).with_name("development.jsonl")
FIELDS = {"previous_treatment", "present_illness", "past_history", "chief_complaint", "allergy_history"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate(path=DATA):
    raw = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    require(not re.search(r"(?:[A-Za-z]:[\\/]|https?://|@|\d{11,}|-----BEGIN)", raw),
            "疑似包含路径、链接、身份或凭据，需人工检查")
    rows = [json.loads(line) for line in raw.splitlines()]
    ids, texts = set(), set()
    for case in rows:
        key = case["id"]
        require(key not in ids and re.fullmatch(case["group"]+r"\d{2}",key), "编号异常 "+key)
        ids.add(key)
        require(case["origin"]=="原创合成" and case["split"]=="development", key)
        turns = case["turns"]
        transcript = tuple(t["text"] for t in turns)
        require(transcript and transcript not in texts, "对话为空或重复 "+key)
        texts.add(transcript)
        for n,t in enumerate(turns,1):
            require(t["id"]==f"u{n}" and t["role"] in {"医生","患者","家属","未知"} and t["text"].strip(), key)
        quotes = {t["id"]:t["text"] for t in turns}
        require(case["decision_sources"]==list(quotes) and case["do_not_infer"].strip(), key)
        require(all(w.strip() for w in case["reject_literals"]),key)
        require(case["review"] in {"silent","clarify_fact"} and
                (case["review"]=="clarify_fact")==bool(case["clarify"]),key)
        for fact in case["facts"]:
            require(fact["field"] in FIELDS and fact["meaning"].strip() and fact["sources"],key)
            for src in fact["sources"]:
                require(quotes.get(src["turn"])==src["quote"],"引文与轮次不符 "+key)
            groups = fact["require_all"]
            require(groups and all(g and all(a.strip() for a in g) for g in groups),key)
    counts=Counter(c["group"] for c in rows)
    require(counts=={g:6 for g in "MSCFQ"},"五组各需六条")
    return rows,dict(cases=len(rows),turns=sum(len(c["turns"]) for c in rows),
                     facts=sum(len(c["facts"]) for c in rows),groups=counts,
                     review=Counter(c["review"] for c in rows),
                     utf8_lf_sha256=sha256(raw.encode()).hexdigest())


if __name__=="__main__":
    print(json.dumps(validate()[1],ensure_ascii=False,indent=2))
