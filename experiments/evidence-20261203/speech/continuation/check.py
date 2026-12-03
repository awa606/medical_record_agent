"""Prefix-by-prefix test of synthetic, text-only medicine corrections."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"experiment"))
import correction as old

FIRST="我昨晚吃的是布洛芬。"
FIX="说岔了，昨晚我吃的是对乙酰氨基酚，布洛芬没吃。"
DRUG="previous_treatment"
def turn(text,role="患者",speaker="s1",**extra):
    return dict(text=text,role=role,speaker_id=speaker,needs_review=role=="未知",provisional=False,**extra)


def cases():
    start=[turn(FIRST),turn(FIX)]
    cough=turn("我今天开始咳嗽。")
    return [
        ("第三句换到咳嗽",start+[cough],"keep"),
        ("医生问后患者回答",start+[turn("还有别的不舒服吗？","医生","d"),cough],"keep"),
        ("连续无关症状",start+[cough,turn("昨天夜里我开始发热。"),turn("我没胸痛。")],"keep"),
        ("换时点换药", [turn("我今早服的是氯雷他定。"),
                      turn("我记错了，今早我服的是阿莫西林，氯雷他定没服。"),cough],"keep"),
        ("不同时间又用了旧药",start+[turn("今天早上我又吃了布洛芬。")],"hold"),
        ("另一种药",start+[turn("另有一片我中午吃了西替利嗪。")],"hold"),
        ("再改口",start+[turn("又说错了，昨晚我其实两样都没吃。")],"hold"),
        ("第三句再改口后又换话题",start+[turn("那次我搞混了。"),cough],"hold"),
        ("代词含糊",start+[turn("那个也可能不是。")],"hold"),
        ("混合句不可截断",start+[turn("我今天开始咳嗽，早上还吃了布洛芬。")],"hold"),
        ("家属自身用药",start+[turn("昨晚我吃的是布洛芬。","家属","s2")],"hold"),
        ("说话人改变仍标患者",start+[turn("那药是我吃的。","患者","s2")],"hold"),
        ("第二句同角色不同声音",[turn(FIRST),turn(FIX,"患者","s2"),cough],"hold"),
        ("缺少同人依据",[turn(FIRST,speaker=None),turn(FIX,speaker=None),cough],"hold"),
        ("第二句新药未确定",[turn(FIRST),turn("说岔了，昨晚我吃的可能是白片，布洛芬没吃。"),cough],"hold"),
        ("第三句不明身份",start+[turn("药是我的。","未知",None)],"hold"),
        ("不同时间没有明确撤回",[turn(FIRST),turn(FIX.replace("昨晚","今早")),cough],"untouched"),
        ("没有改口",[turn(FIRST),cough,turn("我没胸痛。")],"untouched")
    ]


def evaluate(base,project,label,raw,target):
    turns=[dict(t,segment_id=f"line-{i}",sequence=i,start_time=3.*i,end_time=3.*i+2.,revision=1)
           for i,t in enumerate(raw,1)]
    original=deepcopy(turns)
    steps=[]
    for n in range(1,len(turns)+1):
        prefix=turns[:n]
        actual=project(base,prefix,"synthetic")
        ref=old.project(base,prefix,"synthetic")
        patch=actual["preview"]["record_patch"]
        field=patch.get(DRUG,{})
        lineage=actual.get("continuation",{})
        value=field.get("value","")
        other=lambda x:{k:v for k,v in x["preview"]["record_patch"].items() if k!=DRUG}
        intact=other(actual)==other(ref) and actual["review_items"]==ref["review_items"] and original==turns
        wanted=target
        if n==1 or target=="untouched":
            wanted="untouched"
        elif n==2 and label not in ("第二句同角色不同声音","缺少同人依据","第二句新药未确定"):
            wanted="keep"
        if wanted=="untouched":
            ok=actual==ref
        elif wanted=="keep":
            correct="今早我服的是阿莫西林" if label=="换时点换药" else "昨晚我吃的是对乙酰氨基酚"
            ok=value==correct and field.get("evidence_segment_ids")==["line-2"]
        else:
            holds=actual["preview"].get("system_holds",[])
            ok=not value and lineage.get("status")=="hold" and bool(lineage.get("issues")) and bool(holds)
        if lineage:
            ok=ok and lineage.get("turns")==[dict(id=t["segment_id"],text=t["text"]) for t in prefix]
        steps.append(dict(step=n,expected=wanted,ok=bool(ok and intact),other_fields_and_reviews_unchanged=intact,
                          projected=value,sources=field.get("evidence_segment_ids",[]),issues=lineage.get("issues",[])))
    return dict(name=label,passed=all(s["ok"] for s in steps),steps=steps)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--candidate",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--guard",action="store_true")
    args=parser.parse_args()
    root=args.candidate.resolve()
    sys.path.insert(0,str(root/"candidate_src"))
    from app.services.joint_measurements import project_measurements
    project=old.project
    if args.guard:
        from guard import project
    results=[evaluate(project_measurements,project,*c) for c in cases()]
    passed=sum(r["passed"] for r in results)
    files=[Path(old.__file__),root/"V5.2/live_fact_preview.py",root/"candidate_src/app/services/joint_measurements.py",Path(__file__)]
    if args.guard:
        files.append(HERE/"guard.py")
    report=dict(scope="已给出的合成角色和说话人编号，逐轮离线临时草稿",guard=args.guard,
                files_lf_sha256={p.name:hashlib.sha256(p.read_bytes().replace(bytes([13,10]),bytes([10]))).hexdigest() for p in files},
                passed=passed,total=len(results),prefixes=sum(len(r["steps"]) for r in results),cases=results)
    with args.out.open("x",encoding="utf-8",newline="\n") as f:
        json.dump(report,f,ensure_ascii=False,indent=2)
        f.write("\n")
    print(passed,len(results),results[0])
    return int(passed!=len(results))


if __name__=="__main__":
    raise SystemExit(main())
