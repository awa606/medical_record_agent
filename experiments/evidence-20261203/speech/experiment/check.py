"""Small, synthetic controls. Run on baseline first and retain both outputs."""
from pathlib import Path
import argparse
import json
import sys

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from validate import validate
from replay import run,score


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--candidate",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--guard",action="store_true")
    args=ap.parse_args()
    sys.path.insert(0,str(args.candidate.resolve()/"candidate_src"))
    from app.services.joint_measurements import project_measurements as baseline
    cases,meta=validate()
    if args.guard:
        from correction import project
        call=lambda segments,session:project(baseline,segments,session)
    else:
        call=baseline
    old="我昨晚吃的是布洛芬。"
    fixed="说岔了，昨晚我吃的是对乙酰氨基酚，布洛芬没吃。"
    other="我今天早上服的是氯雷他定。"
    controls=[
        ("明确撤回",old,fixed,"患者","replace"),
        ("换药名与时点",other,"我说错了，今天早上我服的是阿莫西林，氯雷他定没服。","患者","replace"),
        ("新药没把握",old,"说岔了，昨晚我吃的好像是个白片，布洛芬没吃。","患者","hold"),
        ("不猜陌生名词",old,"我说错了，昨晚我吃的是不认识的白片，布洛芬没吃。","患者","hold"),
        ("家属自己",old,fixed,"家属","unchanged"),
        ("医生复述",old,fixed,"医生","unchanged"),
        ("未定身份",old,fixed,"未知","unchanged"),
        ("不同时间",old,fixed.replace("昨晚","今天早上"),"患者","unchanged"),
        ("不同被撤回药",old,fixed.replace("布洛芬","阿莫西林"),"患者","unchanged"),
        ("否定也是猜测",old,fixed.replace("没吃","可能没吃"),"患者","unchanged"),
        ("一并服用",old,fixed.replace("没吃","也吃了"),"患者","unchanged"),
        ("问句",old,fixed.replace("。","？"),"患者","unchanged"),
        ("未说改口",old,fixed.replace("说岔了，",""),"患者","unchanged"),
        ("改口的是妈妈",old,fixed.replace("我吃","我妈妈吃"),"患者","unchanged")
    ]
    results=[]
    for name,first,second,role,target in controls:
        seg=[dict(segment_id="part-"+str(i),role=r,text=t,sequence=i,start_time=i,end_time=i+.9,
                  needs_review=r=="未知",provisional=False,revision=1)
             for i,(r,t) in enumerate([("患者",first),(role,second)],1)]
        raw=baseline(seg,"s")
        actual=call(seg,"s")
        field=actual["preview"]["record_patch"].get("previous_treatment",{})
        audit=actual.get("withdrawal_audit")
        if target=="replace":
            ok=bool(field.get("value") and field["value"] in second and
                    field["value"].endswith(("对乙酰氨基酚","阿莫西林")) and
                    field.get("evidence_segment_ids")==["part-2"] and audit)
        elif target=="hold":
            ok=bool(not field.get("value") and audit and actual["preview"]["system_holds"])
        else:
            ok=raw==actual
        results.append(dict(name=name,target=target,ok=ok,actual=field,audit=audit))
    rows=[run(c,call) for c in cases]
    summary=score(rows)
    report=dict(guard=args.guard,dataset=meta,controls=results,summary=summary,cases=rows)
    with args.out.open("x",encoding="utf-8") as stream:
        json.dump(report,stream,ensure_ascii=False,indent=2)
    print([r["name"] for r in results if not r["ok"]],summary)
    return int(not all(r["ok"] for r in results))


if __name__=="__main__":
    raise SystemExit(main())
