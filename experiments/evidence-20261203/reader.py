"""Build a self-contained local reader from reviewed synthetic material. No server."""
from pathlib import Path
import json,sys
from html import escape as e
from urllib.parse import urlsplit
p=Path(__file__).resolve().parent
def load(n):return json.loads((p/'knowledge'/n).read_bytes())
catalog=load('catalog.json')
docs={d['id']:d for d in catalog['sources']}
score=load('focused_results.json')
scope={'all':'通用章节','adult':'成人','child':'儿童','unknown':'年龄未知','pediatric':'儿童','children':'儿童'}
parts=[]
def card(group,title,brief,details):
    parts.append(f'<details data-group="{group}"><summary>{e(title)}<small>{e(brief)}</small></summary>{details}</details>')
for line in (p/'speech/development.jsonl').read_text('utf-8-sig').splitlines():
    x=json.loads(line)
    turns=''.join('<p><b>'+e(t['role'])+'</b>　'+e(t['text'])+'</p>' for t in x['turns'])
    facts='、'.join(f['meaning'] for f in x['facts']) or '不新增肯定事实'
    note='不打断' if x['review']=='silent' else '仅核实事实'
    card('对话',x['id']+'　'+x['turns'][0]['text'],note+' · '+x['do_not_infer'],turns+'<aside>核对目标　'+e(facts)+'<br>'+e(str(x['clarify'] or '无需医生确认发言人'))+'</aside>')
for c in catalog['cards']:
    d=docs[c['source']]
    assert urlsplit(c['link']).hostname in ('www.nhc.gov.cn','www.nhc.gov.cn'.removeprefix('www.'))
    card('章节',c['id']+'　'+c['note'],d['title']+' '+str(d['edition'])+' · '+scope.get(c['scope'],c['scope'])+' · 第'+str(c['pages'])+'页', '<p>'+e(d['scope'])+'</p><aside>'+e(d['gap'])+'</aside><a target="_blank" rel="noopener" href="'+e(c['link'])+'">联网查看官方原文 · '+e(c['section'])+'</a>')
for f,g in [('queries.json','开发查询'),('challenge.json','追加反例')]:
    rows={x['id']:x for x in score[f]['rows']}
    for q in load(f):
        r=rows[q['id']]
        verdict=('命中' if r['rank'] and not r['excluded'] else '需复核') if q['target'] else ('需复核' if r['returned'] else '正确留空')
        card(g,q['id']+'　'+q['query'],scope.get(q['population'],q['population'])+' · '+verdict, '<p>预期　'+e(q['target'] or '没有适用章节')+'</p><p>实际返回　'+e('、'.join(r['returned']) or '空')+'</p><aside>需排除但仍返回　'+e('、'.join(r['excluded']) or '无')+'</aside>')
page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MediListen · 开发资料室</title>
<style>*{box-sizing:border-box}body{margin:auto;max-width:960px;padding:24px;background:#f3f6fa;color:#142d49;font:17px/1.75 "Microsoft YaHei",sans-serif}h1{margin:8px 0;font-size:30px}header{color:#315778;font-weight:bold}input,button{font:inherit;border:1px solid #afc2d5;border-radius:6px;background:white;padding:7px 12px;color:#142d49}input{width:100%;margin:12px 0}button{cursor:pointer;margin:0 6px 8px 0}button[aria-pressed=true]{background:#13395f;color:white}small{display:block;color:#48627a;font-size:15px;font-weight:400;margin-top:4px}details{border:1px solid #d6e1eb;border-radius:8px;background:white;margin:10px 0;padding:14px 18px;overflow-wrap:anywhere}summary{font-weight:600;cursor:pointer}aside{background:#eef5fa;padding:12px;margin:12px 0}a{color:#085388}button:focus-visible,input:focus-visible,summary:focus-visible{outline:3px solid #1972c5}</style>
<header>MediListen　/　研究资料　01</header><h1>从一句原话查到测试预期</h1>
<p>30 例合成对话、15 个官方章节定位、24 道开发查询和 8 道追加反例。展开可查看预期和限制。查询结果来自离线实验，章节未在诊疗系统中启用。仅打开官方原文需要联网。</p>
<label for="q">搜索原话、药名、病种、章节编号或失败项</label><input id="q" type="search" placeholder="试试 布洛芬、儿童、需复核 或 X5">
<nav aria-label="材料分类"></nav><div id="count" role="status"></div><main>"""+''.join(parts)+"""</main>
<script>const q=document.querySelector('input'),items=[...document.querySelectorAll('details')];let active='全部';
function show(){let n=0;for(const el of items){el.hidden=!(active==='全部'||active===el.dataset.group)||!el.textContent.toLowerCase().includes(q.value.trim().toLowerCase());if(!el.hidden)n++}document.getElementById('count').textContent=n?'找到 '+n+' 条':'没有匹配项，请换词或清除筛选';document.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(active===b.textContent)))}
for(const g of ['全部',...new Set(items.map(e=>e.dataset.group))]){const b=document.createElement('button');b.textContent=g;b.onclick=()=>{active=g;show()};document.querySelector('nav').append(b)}q.oninput=show;show()</script></html>"""
with Path(sys.argv[1]).open('x',encoding='utf8') as f:f.write(page)
print(len(parts))
