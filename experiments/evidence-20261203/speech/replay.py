"""Offline adapter for a trusted local joint_measurements candidate. No service required."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
import unicodedata
from validate import validate


def norm(s):
    return unicodedata.normalize("NFKC", str(s)).casefold()


def run(case, project):
    inputs = [dict(segment_id=t["id"],text=t["text"],role=t["role"] if t["role"]!="未知" else None,
                   sequence=i,start_time=(i-1)*3.,end_time=3.*i-.25,needs_review=t["role"]=="未知",
                   provisional=False,revision=1) for i,t in enumerate(case["turns"],1)]
    result = project(inputs,"synthetic-"+case["id"])
    blocks = [(k,v.get("value",""),v.get("evidence_segment_ids",[]))
              for k,v in result["preview"]["record_patch"].items() if v.get("value")]
    blocks += [("present_illness", " ".join(str(item.get(k) or "") for k in
               ("display_text","when","ordinal","value_c")),item["source_segment_ids"])
               for item in result["items"]]
    facts=[]
    for f in case["facts"]:
        required = {src["turn"] for src in f["sources"]}
        def matches(text):
            return all(any(norm(a) in norm(text) for a in group) for group in f["require_all"])
        same=[(text,ids) for field,text,ids in blocks if field==f["field"]]
        facts.append(dict(field=f["field"],target=f["meaning"],term_hit=any(matches(t) for t,_ in same),
                          hit=any(matches(t) and required<=set(ids) for t,ids in same)))
    flags=[s for s in case["reject_literals"] if any(norm(s) in norm(t) for _,t,_ in blocks)]
    return dict(id=case["id"],blocks=blocks,review_items=result["review_items"],expected=case["review"],
                facts=facts,literal_flags_for_manual_reading=flags)


def score(rs):
    facts=[f for r in rs for f in r["facts"]]
    return dict(cases=len(rs),targets=len(facts),term_hits=sum(f["term_hit"] for f in facts),
                term_and_source_hits=sum(f["hit"] for f in facts),
                flagged_cases=sum(bool(r["literal_flags_for_manual_reading"]) for r in rs),
                review_counts=Counter(r["expected"]+("_pending" if r["review_items"] else "_quiet") for r in rs))


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--candidate",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True)
    args=ap.parse_args()
    cases,meta=validate()
    base=args.candidate.resolve()
    sys.path.insert(0,str(base/"candidate_src"))
    from app.services.joint_measurements import project_measurements
    files=["candidate_src/app/services/joint_measurements.py","V5.2/live_fact_preview.py"]
    hashes={p:sha256((base/p).read_bytes()).hexdigest() for p in files}
    rows=[run(c,project_measurements) for c in cases]
    summary={g:score([r for r in rows if r["id"].startswith(g)]) for g in "MSCFQ"}
    summary["all"]=score(rows)
    report=dict(scope="纯文本规则投影。输入含角色，时间为占位。字面命中、引用编号与待核条数仅供定位，需逐案人工复核。",dataset=meta,
                rule_files=hashes,summary=summary,cases=rows)
    with args.out.open("x",encoding="utf-8") as stream:
        json.dump(report,stream,ensure_ascii=False,indent=2)
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
