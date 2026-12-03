# 1201D → 1201E: 종료 기준 불필요 후보(사용자 12-02 승인)를 지움으로 · 그 자리를 「같은 내용」으로 가리키던 줄은 원래 갈 곳이 남기는 쪽이면 되살리고, 아니면 같은 이유로 지움
import json, re, sys, collections
sys.path.insert(0, '검토'); import importlib; 후보 = importlib.import_module('데스크톱-더지움-후보')
REX = [(n, re.compile(p)) for _, n, p in 후보.ROWS]
def 묶음(p):
    for n, r in REX:
        if r.search(p): return n
rows = [json.loads(l) for l in open('대응표/대응표-1201D.jsonl')]
orig = {(r['기기'], r['뿌리'], r['경로']): r for r in map(json.loads, open('대응표/대응표-데스크톱.jsonl'))}
rm = {}
for r in rows:
    if r['기기'] == '데스크톱' and r['갈곳'] != '지움':
        n = 묶음(r['새경로'])
        if n: rm[r['새경로']] = n
c = collections.Counter()
for r in rows:
    if r['기기'] == '데스크톱' and r['새경로'] in rm and r['갈곳'] != '지움':
        r.update(갈곳='지움', 이유='종료 기준 불필요(사용자 12-02) — ' + rm[r['새경로']], 새경로=''); c['지움'] += 1
for r in rows:
    m = r['이유']
    if m.startswith('같은 내용 — 남은 자리 '):
        p = m.split(':', 1)[1]
        if p in rm:
            o = orig[(r['기기'], r['뿌리'], r['경로'])]
            if o['갈곳'] != '지움' and not 묶음(o['새경로']) and not rm[p].startswith('문서 원본'):   # 형식 중복은 내용 기준이라 자리가 달라도 지움
                r.update(갈곳=o['갈곳'], 새경로=o['새경로'], 이유=o['이유'] + ' · 같은 내용의 사본이 지워져 되살림(12-02)'); c['되살림'] += 1; print('되살림', o['새경로'])
            else:
                r['이유'] = '종료 기준 불필요(사용자 12-02) — ' + (묶음(o['새경로']) or rm[p]) + ' · 같은 내용'; c['이유만'] += 1
자리 = collections.defaultdict(set)
for r in rows:
    if r['갈곳'] != '지움': 자리[(r['갈곳'], r['새경로'])].add(r['기기'] + r['뿌리'] + r['경로'])
print(dict(c), '겹침', sum(1 for v in 자리.values() if len(v) > 1), dict(collections.Counter(r['갈곳'] for r in rows)))
open('대응표/대응표-1201E.jsonl', 'w').write(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))
