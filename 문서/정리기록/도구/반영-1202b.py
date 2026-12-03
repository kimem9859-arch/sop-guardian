# 1201E → 1201F: 기타 참고 자료(사용자 12-02) — 양식 · 공식 문서 · 멘토 · 선배 자료를 드라이브 기타참고/ 로(교내 캡스톤 출품 목록은 채워진 판이라 융합프로젝트/교내대회/) · 수행일지 만들기 도구 · 지침은 GitHub 로 되살림
import json, re, sys, os, collections
DRY = '--실행' not in sys.argv
T = '기타참고/'
D = '/mnt/d/SOP가디언/문서/'; K = '/mnt/d/문서/카카오톡 받은 파일/'; B = '/home/kimem/project-docs/백업/한이음/00_공고문·양식/'; H = '/home/kimem/project-docs/hanium-장려상/'; P = '/home/pi/Documents/'
SEL = [  # (원본 전체 경로 정규식, 새 폴더, 하위 경로 살림 기준(없으면 파일 이름만))
 (re.escape(B) + r'2026 한이음 드림업 공모전 공고문\.pdf$', T + '공식문서/한이음', None),
 (re.escape(K) + r'2026년 제5회 충북 AI 성과발표회.*공문.*', T + '공식문서/충북AI성과발표회', None),
 (re.escape(K) + r'2026년 캡스톤 프로젝트 경진대회 자체 계획.*\.hwp$', T + '공식문서/교내캡스톤', None),
 (re.escape(B) + r'붙임 2\. 서류양식.*/\[서식1\].*\.(docx|hwpx?)$', T + '양식/한이음/개발보고서', None),
 (re.escape(B) + r'붙임 2\. 서류양식.*/\[서식2\].*\.(pptx|pdf)$', T + '양식/한이음/제작설계서', None),
 (re.escape(H) + r'결과보고서/2026_결과보고서_서식/\[결과보고서 (워드|한글)서식\][^:]*$', T + '양식/한이음/결과보고서', None),
 (re.escape(H) + r'(도구/발표덱/틀|제작설계서/틀|도구/서식견본)/', T + '양식/한이음/서식틀', H),
 (re.escape(D) + r'융합프로젝트/계획서/2026-09_2학기계획서/양식/.*\.hwp$', T + '양식/학교-융합프로젝트', None),
 (r'/home/kimem/project-docs/융합프로젝트/수행일지/양식\.hwp$', T + '양식/학교-융합프로젝트/수행일지', None),
 (re.escape(D) + r'융합프로젝트/발표/2026-05_상반기발표/양식/프로젝트 4조 기말 발표 양식 \(1\)\.pptx$', T + '양식/학교-융합프로젝트', None),
 (re.escape(K) + r'2026년 캡스톤 프로젝트 작품 출품 목록\(양식\).*\.xlsx$', '융합프로젝트/교내대회', None),
 (re.escape(P) + r'2026_충북AI성과발표회_양식\.docx$', T + '양식/충북AI성과발표회', None),
 (re.escape(D) + r'참고자료/멘토 참고자료/', T + '멘토·선배 자료/멘토 참고자료', D + '참고자료/멘토 참고자료/'),
 (re.escape(D) + r'참고자료/(3월29일_ 2023년 한이음 ICT멘토링 프로젝트 수행계획서\.docx|SI회사의 SW개발방법의 변화_v2\.6\.pptx)$', T + '멘토·선배 자료/멘토 참고자료', None),
 (re.escape(D) + r'참고자료/2025학년도 선배 프로젝트/', T + '멘토·선배 자료/2025학년도 선배 프로젝트(교내)', None),
 (re.escape(K) + r'2021 한이음 공모전 발표자료_2\.pptx$', T + '멘토·선배 자료/이전 한이음 참가팀', None),
 (re.escape(P) + r'한이음-제출문서/참고자료/20260906-2041_타팀예시_제작설계서_60p\.pdf$', T + '멘토·선배 자료/이전 한이음 참가팀', None),
]
rows = [json.loads(l) for l in open('대응표/대응표-1201E.jsonl')]
prev = {(r['기기'], r['뿌리'], r['경로']): r for r in map(json.loads, open('대응표/대응표-1201D.jsonl'))}
kept = {r['md5']: r['갈곳'] + ':' + r['새경로'] for r in rows if r['갈곳'] != '지움' and r['md5']}
c = collections.Counter(); 자리 = set(r['새경로'] for r in rows if r['갈곳'] == '드라이브')
for r in rows:
    if r['갈곳'] != '지움' or r['종류'] != 'f' or r['크기'] == 0: continue
    full = r['뿌리'] + '/' + r['경로']
    for rx, folder, base in SEL:
        if re.search(rx, full):
            if r['md5'] in kept: c['이미 남음'] += 1; print('이미 남음', full[-70:], '→', kept[r['md5']][:70]); break
            sub = os.path.relpath(full, base) if base else os.path.basename(full)
            new = folder + '/' + sub
            assert new not in 자리, new
            기준 = base.rstrip('/') if base else os.path.dirname(full)
            r.update(원본기준=기준, 상대=os.path.relpath(full, 기준), 새자리=folder, 갈곳='드라이브', 새경로=new, 이유='기타 참고 자료(사용자 12-02) — ' + folder.split('/')[1]); kept[r['md5']] = '드라이브:' + new; 자리.add(new)
            c['드라이브'] += 1; print(f"{r['크기']/1e6:5.1f}MB {new}"); break
for r in rows:   # 수행일지 만들기 도구 · 지침 — GitHub 로 되살림(가린 판은 커밋에서 되돌림)
    o = prev.get((r['기기'], r['뿌리'], r['경로']))
    if r['갈곳'] == '지움' and o and o['갈곳'] == '깃허브' and o['새경로'].startswith('문서/융합프로젝트/수행일지/'):
        r.update(갈곳='깃허브', 새경로=o['새경로'], 이유=o['이유'] + ' · 참고용으로 되살림(사용자 12-02)'); c['깃허브 되살림'] += 1; print('GitHub', o['새경로'])
s = sum(r['크기'] for r in rows if r['이유'].startswith('기타 참고 자료'))
print(dict(c), f'드라이브 추가 {s/1e6:.1f}MB', dict(collections.Counter(r['갈곳'] for r in rows)))
kept2 = {r['md5']: r['새경로'] for r in rows if r['이유'].startswith('기타 참고 자료')}
for r in rows:
    if r['갈곳'] == '지움' and r['md5'] in kept2 and r['크기'] > 0: r['이유'] = '같은 내용 — 남은 자리 드라이브:' + kept2[r['md5']]
if not DRY: open('대응표/대응표-1201F.jsonl', 'w').write(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows)); print('씀')
