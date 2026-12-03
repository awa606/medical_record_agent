"""Offline chapter lookup. No network, inference, patient reads, or writes to source DB."""
import argparse, hashlib, json, pathlib, re, sqlite3
BASE=pathlib.Path(__file__).resolve().parent
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def read(name): return json.loads((BASE/name).read_text(encoding='utf8'))
def terms(s):
    return {w[i:i+2] for w in re.findall(r'[\u3400-\u9fffA-Za-z0-9]+',s.lower()) for i in range(len(w)-1)}
def query_only(path):
    if pathlib.Path(str(path)+'-wal').exists(): raise ValueError('Use a consistent snapshot without a WAL')
    db=sqlite3.connect(path.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
    try:
        return db.execute("""select d.content_sha256,k.content_sha256,s.title,k.section,k.content
        from knowledge_chunk k join knowledge_document d using(document_id)
        join knowledge_document_source s using(document_id)
        where d.is_current=1 and d.is_active=1 order by 1,2""").fetchall()
    finally: db.close()
def in_scope(card,group):
    return card['scope']=='all' or card['scope']==group or (card['scope']=='child' and group=='infant_lt6m')
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--db',type=pathlib.Path,help='optional existing knowledge snapshot, added only as distractors')
    args=p.parse_args()
    cat=read('catalog.json')
    questions=read('queries.json')
    cards={c['id']:c for c in cat['cards']}
    docs={d['id']:d for d in cat['sources']}
    assert len(cards)==len(cat['cards']) and len({q['id'] for q in questions})==len(questions)
    assert all((q['target'] is None or q['target'] in cards) and set(q['exclude'])<=set(cards)|{'*'} for q in questions)
    corpus={k:docs[c['source']]['title']+' '+c['note'] for k,c in cards.items()}
    old=query_only(args.db) if args.db else []
    for i,(_,_,title,section,body) in enumerate(old): corpus['legacy-'+str(i+1)]=title+' '+section+' '+body
    con=sqlite3.connect(':memory:')
    con.execute('create virtual table idx using fts5(id unindexed, words)')
    con.executemany('insert into idx values (?,?)',[(k,' '.join(sorted(terms(s)))) for k,s in corpus.items()])
    def lookup(text,group,scoped):
        words=terms(text)
        if not words:return []
        ids=[r[0] for r in con.execute('select id from idx where idx match ? order by rank,id',(' OR '.join(sorted(words)),))]
        if not scoped:return ids[:5]
        # Restrict to reviewed navigation inventory. Unknown legacy scopes are withheld.
        if re.search('剂量|处方|确诊|单凭|只凭',text):return []
        if group=='unknown' and re.search('分组|月龄|年龄分型',text):return []
        focus=terms(re.sub('流行性感冒|流感|儿童腺病毒肺炎|腺病毒肺炎|百日咳',' ',text))
        return [k for k in ids if k in cards and in_scope(cards[k],group) and focus & terms(cards[k]['note'])][:5]
    result={'sha256':{n:sha(BASE/n) for n in ['catalog.json','queries.json','compare.py']},
            'sqlite':sqlite3.sqlite_version,'cards':len(cards),'legacy_count':len(old),
            'legacy_fingerprint':hashlib.sha256(json.dumps(old,ensure_ascii=False).encode()).hexdigest() if old else None,'methods':{}}
    for scoped in (False,True):
        rows=[]
        for q in questions:
            ids=lookup(q['query'],q['population'],scoped)
            target=q['target']
            bad=ids if '*' in q['exclude'] else sorted(set(q['exclude'])&set(ids))
            rows.append(dict(id=q['id'],rank=ids.index(target)+1 if target in ids else None,returned=ids,unexpected=bad,
                             wrong_population=[i for i in ids if i in cards and not in_scope(cards[i],q['population'])]))
        pos=[r for q,r in zip(questions,rows) if q['target']]
        neg=[r for q,r in zip(questions,rows) if not q['target']]
        result['methods']['scope_and_intent' if scoped else 'lexical']={
          'answerable':len(pos),'top1':sum(r['rank']==1 for r in pos),'top5':sum(bool(r['rank']) for r in pos),
          'strict_top5_without_excluded':sum(bool(r['rank']) and not r['unexpected'] and not r['wrong_population'] for r in pos),
          'mrr5':round(sum(1/r['rank'] for r in pos if r['rank'])/len(pos),4),
          'unanswerable':len(neg),'empty':sum(not r['returned'] for r in neg),
          'queries_with_wrong_population_card':sum(bool(r['wrong_population']) for r in rows),'rows':rows}
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
