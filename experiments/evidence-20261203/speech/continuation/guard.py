"""Isolated replay only. Keep a verified two-turn change across unrelated turns."""
from copy import deepcopy
import re

import correction

FIELD="previous_treatment"
SYMPTOM=r"(?:咳嗽|发热|发烧|鼻塞|咽痛|头疼|胸痛|流鼻涕)"
TIME=r"(?:今天|昨天|昨晚|今早|前天|刚才)(?:早上|晚上|夜里|下午)?"
STATEMENT=re.compile(rf"(?:{TIME})?我?(?:{TIME})?(?:开始|还有|没有|没|也有|有)?{SYMPTOM}[。.]?")
QUESTION=re.compile(r"(?:还有|有)(?:别的|其他)(?:哪里|什么)?不舒服吗[？?]?")


def unrelated(t,patient):
    if t.get("needs_review", True) or t.get("provisional",True):
        return False
    text=t["text"].strip()
    if t.get("role")=="医生":
        return bool(QUESTION.fullmatch(text) and t.get("speaker_id") and t["speaker_id"]!=patient)
    return bool(patient and t.get("speaker_id")==patient and t.get("role")=="患者" and STATEMENT.fullmatch(text))


def project(base,segments,session):
    current=correction.project(base,segments,session)
    if len(segments)<2:
        return current
    pair=current if len(segments)==2 else correction.project(base,segments[:2],session)
    original=pair.get("withdrawal_audit")
    if not original:
        return current
    out=deepcopy(current)
    # The old two-turn adapter assumes identical patient labels imply one person.
    # Retain its proposed action only as evidence until identity is checked.
    out.pop("withdrawal_audit",None)
    patient=segments[0].get("speaker_id")
    issues=[]
    def flag(t,why):
        issues.append(dict(id=t["segment_id"],reason=why))
    if not patient or patient!=segments[1].get("speaker_id"):
        flag(segments[1],"无法确认前两句来自同一人，暂停采用这组用药信息。")
    if original["action"]!="replace":
        flag(segments[1],"旧药已被否定，新药名称仍需查证。")
    seen={s["segment_id"] for s in segments[:2]}
    for prior,t in zip(segments[1:],segments[2:]):
        key=t.get("segment_id")
        if not key or key in seen or prior["sequence"]>=t["sequence"] or prior["end_time"]>t["start_time"]:
            flag(t,"来源编号、时序或重叠情况不清，暂不合并。")
        elif not unrelated(t,patient):
            flag(t,"后续发言可能涉及另一笔用药、更正或其他人，暂不合并。")
        seen.add(key)
    preview=out["preview"]
    patch=preview["record_patch"]
    prior_projection=patch.pop(FIELD,None)
    out["continuation"]=dict(status="hold" if issues else "keep",issues=issues,
                             turns=[dict(id=t["segment_id"],text=t["text"]) for t in segments],
                             candidate_only=deepcopy(original),unfiltered_projection=prior_projection)
    if not issues:
        patch[FIELD]=deepcopy(pair["preview"]["record_patch"][FIELD])
    else:
        # Explicit internal uncertainty, never an identity prompt or inferred replacement.
        preview.setdefault("system_holds",[]).append(dict(
            field=FIELD,reason=" ".join(dict.fromkeys(i["reason"] for i in issues)),
            quote=segments[1]["text"],evidence_segment_ids=[s["segment_id"] for s in segments],
            start_time=segments[0]["start_time"],end_time=segments[-1]["end_time"]))
    return out
