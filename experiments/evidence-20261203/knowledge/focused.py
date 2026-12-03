"""Development follow-up, after inspecting earlier misses. No label or ID used in ranking."""
from compare import BASE,read,sha,terms,in_scope
import json,re,sqlite3
TOPICS={'F':('流行性感冒','流感'),'P':('百日咳',),'A':('腺病毒肺炎',)}
ALIASES={'拍片':'影像学','片子':'影像学','胸片':'影像学','咳完':'咳后','吐':'呕吐','晚上':'夜间',
         '区分':'鉴别','分辨':'鉴别','早些':'早期','病情重':'重症','更容易':'高危人群','风险大':'高危人群',
         '临床表现':'症状 起病','血清':'血清学','高风险':'高危人群'}
def lookup(text,group,cards,db):
    topics=[k for k,ns in TOPICS.items() if any(n in text for n in ns)]
    if len(topics)!=1 or re.search('剂量|处方|确诊|单凭|只凭|开药|排除掉|不要查',text):return []
    if group=='unknown' and re.search('分组|月龄|分型|频率|年龄',text):return []
    if re.search('月龄|个月|新生儿|婴儿',text) and group!='infant_lt6m':return []
    s=text
    for t in TOPICS[topics[0]]: s=s.replace(t,' ')
    extra=' '.join(v for k,v in ALIASES.items() if k in s)
    words=terms(s+' '+extra)
    if not words:return []
    matches=db.execute('select id from idx where idx match ? order by rank,id',(' OR '.join(sorted(words)),))
    return [k for k, in matches if cards[k]['source']==topics[0] and in_scope(cards[k],group)][:5]
def main():
    cards={c['id']:c for c in read('catalog.json')['cards']}
    db=sqlite3.connect(':memory:')
    db.execute('create virtual table idx using fts5(id unindexed, words)')
    db.executemany('insert into idx values (?,?)',[(k,' '.join(sorted(terms(c['note'])))) for k,c in cards.items()])
    out={'sha256':{n:sha(BASE/n) for n in ['catalog.json','queries.json','challenge.json','compare.py','focused.py']}}
    for file in ('queries.json','challenge.json'):
        rows=[]
        for q in read(file):
            ids=lookup(q['query'],q['population'],cards,db)
            t=q['target']
            rows.append(dict(id=q['id'],target=t,returned=ids,rank=ids.index(t)+1 if t in ids else None,
                excluded=[k for k in ids if '*' in q['exclude'] or k in q['exclude'] or not in_scope(cards[k],q['population'])]))
        pos=[r for r in rows if r['target']]
        neg=[r for r in rows if not r['target']]
        out[file]=dict(answerable=len(pos),top1=sum(r['rank']==1 for r in pos),top5=sum(bool(r['rank']) for r in pos),
          strict=sum(bool(r['rank']) and not r['excluded'] for r in pos),unanswerable=len(neg),empty=sum(not r['returned'] for r in neg),rows=rows)
    print(json.dumps(out,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
