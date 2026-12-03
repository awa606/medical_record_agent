"""Two-utterance synthetic experiment only. No persistence or approval semantics."""
from copy import deepcopy
import re

WINDOW=r"今天早上|今天中午|今天晚上|昨天早上|昨晚|昨夜|前晚|今早|中午"
NAMED=frozenset(("布洛芬","对乙酰氨基酚","扑热息痛","阿莫西林","氯雷他定","西替利嗪","二甲双胍"))
ALIAS={"扑热息痛":"对乙酰氨基酚"}
OLD=re.compile(rf"我(?P<when>{WINDOW})(?:吃|服|服用)的是(?P<old>[\u4e00-\u9fff]{{2,15}})[。.]?")
NEW=re.compile(rf"(?:我)?(?:说错了|说岔了|记错了|讲错了)[，,]"
               rf"(?P<replacement>(?P<when>{WINDOW})我(?:吃|服|服用)的(?P<certainty>好像是|可能是|是)"
               rf"(?P<new>[\u4e00-\u9fff]{{1,18}}))[，,](?P<old>[\u4e00-\u9fff]{{2,15}})"
               r"(?:没吃|没服|没有吃|没有服用)[。.]?")
FIELD="previous_treatment"


def project(baseline,segments,session):
    raw=baseline(segments,session)
    # Only an isolated two-turn window is eligible. Never rewrite a multi-event field.
    if len(segments)!=2 or any(s.get("role")!="患者" or s.get("needs_review",True)
                                or s.get("provisional",True) for s in segments):
        return raw
    a,b=segments
    if not a.get("segment_id") or not b.get("segment_id") or a["segment_id"]==b["segment_id"]:
        return raw
    if a["sequence"]>=b["sequence"] or a["end_time"]>b["start_time"]:
        return raw
    first=OLD.fullmatch(a["text"].strip())
    second=NEW.fullmatch(b["text"].strip())
    if not first or not second or first["old"] not in NAMED:
        return raw
    if any(first[key]!=second[key] for key in ("old","when")):
        return raw
    old,new=first["old"],second["new"]
    certain=(second["certainty"]=="是" and new in NAMED and ALIAS.get(old,old)!=ALIAS.get(new,new))
    out=deepcopy(raw)
    preview=out["preview"]
    patch=preview["record_patch"]
    previous=patch.pop(FIELD,None)
    out["withdrawal_audit"]=dict(original=a["text"],correction=b["text"],
                                  sources=[a["segment_id"],b["segment_id"]],previous=previous,
                                  action="replace" if certain else "hold")
    if certain:
        patch[FIELD]=dict(value=second["replacement"],temporary=True,state="updated",
                          evidence_segment_ids=[b["segment_id"]])
    else:
        preview.setdefault("system_holds",[]).append(dict(
            field=FIELD,quote=b["text"],reason="原用药说法已被否定，新药名仍待查证。",
            evidence_segment_ids=[b["segment_id"]],start_time=b["start_time"],end_time=b["end_time"]))
    # Keep prior review items and system holds for audit. Only the temporary field changes.
    return out
