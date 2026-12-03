"""결과 중심 HTML 덱 → 편집할 수 있는 PPTX(사용자 2026-10-07 「변환이 아닌 테마 · 스타일 · 문장 · 그림 빠짐없이」).

화면 캡처를 붙이지 않는다. 브라우저(Playwright)로 작업본을 1920×1080 정적 모드로 열어 장마다 보이는 요소의
자리 · 색 · 테두리 · 그림자 · 글(브라우저가 실제로 바꾼 줄 그대로) · 그림을 재고, python-pptx 로 같은 자리에
도형 · 글상자 · 표 · 그림 · 차트를 다시 놓는다. 1 px(무대) = 6350 EMU = 0.5 pt.

쓰는 법(최종발표/ 에서):
  .venv/bin/python 도구/pptx_만들기.py 작업본-결과중심/index.html 발표-결과중심.pptx [--측정 측정.json]
"""
from __future__ import annotations

import argparse
import base64
import copy
import io
import json
import math
import re
import statistics
import sys
import uuid
from pathlib import Path
from urllib.parse import unquote, urlparse

EMU_PX = 6350
아래_비율 = 0.21        # 정확 줄 간격에서 첫 기준선 = 상자 위 + 간격 − 0.21 × 글자 크기(LibreOffice 실측 · 0.205~0.214)
위_비율 = 0.9517        # Pretendard 올림(typo 1949/2048) — 브라우저 글자 상자 위 + 0.9517 × 크기 = 기준선
여유 = 0.06             # 글상자 폭 여유 — 같은 글꼴이라도 다시 줄이 바뀌지 않게
공백_비율 = 0.251       # Pretendard 공백 폭(em) — 브라우저 여백(margin · gap)을 공백 수로 바꿀 때

테마 = {  # 틀/포맷.css :root 색 토큰 → PPTX 테마 색
    "dk1": "2B2B2B", "lt1": "FFFFFF", "dk2": "6B4A3E", "lt2": "FDF4ED",
    "accent1": "D63027", "accent2": "E85D2F", "accent3": "F4A261", "accent4": "2B8A3E",
    "accent5": "6B6B6B", "accent6": "B8241C", "hlink": "D63027", "folHlink": "6B4A3E",
}
_슬라이드_이름 = {"dk1": "tx1", "lt1": "bg1", "dk2": "tx2", "lt2": "bg2"}
테마_이름 = "융합프로젝트 최종 발표"
글꼴_이름 = "Pretendard"
_굵기_글꼴 = {100: "Pretendard Thin", 200: "Pretendard ExtraLight", 300: "Pretendard Light",
            500: "Pretendard Medium", 600: "Pretendard SemiBold", 800: "Pretendard ExtraBold", 900: "Pretendard Black"}


# ── 순수 함수 ─────────────────────────────────────────────

P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"


def px_emu(px: float) -> int:
    return int(round(px * EMU_PX))


def px_pt(px: float) -> float:
    return px * 0.5


def css_색(s: str):
    """'rgb(…)' · 'rgba(…)' · 'transparent' · '#rrggbb' → (RRGGBB, 알파)."""
    s = (s or "").strip()
    if not s or s == "transparent" or s == "none":
        return ("000000", 0.0)
    m = re.match(r"rgba?\(([^)]*)\)", s)
    if m:
        p = [x.strip() for x in re.split(r"[,/\s]+", m[1].strip()) if x.strip()]
        r, g, b = (int(round(float(v))) for v in p[:3])
        a = float(p[3]) if len(p) > 3 else 1.0
        return (f"{r:02X}{g:02X}{b:02X}", a)
    m = re.match(r"#([0-9a-fA-F]{6})", s)
    if m:
        return (m[1].upper(), 1.0)
    return ("000000", 0.0)


def 테마_색(hexv: str):
    for k, v in 테마.items():
        if v == hexv.upper():
            return _슬라이드_이름.get(k, k)
    return None


def _가르기(s: str) -> list[str]:
    """괄호 밖 쉼표로 나눈다."""
    out, 깊이, cur = [], 0, ""
    for ch in s:
        if ch == "(":
            깊이 += 1
        elif ch == ")":
            깊이 -= 1
        if ch == "," and 깊이 == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


_방향 = {"to top": 0, "to right": 90, "to bottom": 180, "to left": 270,
        "to top right": 45, "to right top": 45, "to bottom right": 135, "to right bottom": 135,
        "to bottom left": 225, "to left bottom": 225, "to top left": 315, "to left top": 315}


def 그라데이션(s: str):
    """CSS linear-gradient(첫 겹) → {'ooxml각': 도, '멈춤': [(위치 0~1, RRGGBB, 알파)]}."""
    m = re.search(r"linear-gradient\((.*)\)", s or "")
    if not m:
        return None
    # 첫 겹만 — 괄호 짝 맞춰 자르기
    본문, 깊이 = "", 1
    for ch in (s or "")[m.start(1):]:
        if ch == "(":
            깊이 += 1
        elif ch == ")":
            깊이 -= 1
            if 깊이 == 0:
                break
        본문 += ch
    부분 = _가르기(본문)
    각 = 180.0
    if 부분 and (부분[0].endswith("deg") or 부분[0].startswith("to ")):
        첫 = 부분.pop(0)
        각 = float(첫[:-3]) if 첫.endswith("deg") else _방향.get(첫, 180)
    멈춤 = []
    for p in 부분:
        cm = re.match(r"(rgba?\([^)]*\)|#[0-9a-fA-F]{6}|transparent)\s*([\d.]+%)?", p)
        if not cm:
            continue
        색, 알 = css_색(cm[1])
        멈춤.append([float(cm[2][:-1]) / 100 if cm[2] else None, 색, 알])
    if not 멈춤:
        return None
    if 멈춤[0][0] is None:
        멈춤[0][0] = 0.0
    if 멈춤[-1][0] is None:
        멈춤[-1][0] = 1.0
    i = 0
    while i < len(멈춤):          # 위치 없는 멈춤은 앞뒤 사이에 고르게
        if 멈춤[i][0] is None:
            j = i
            while 멈춤[j][0] is None:
                j += 1
            a, b = 멈춤[i - 1][0], 멈춤[j][0]
            for k in range(i, j):
                멈춤[k][0] = a + (b - a) * (k - i + 1) / (j - i + 1)
            i = j
        i += 1
    for k, st in enumerate(멈춤):  # 완전 투명 멈춤은 이웃 색을 쓴다(OOXML 은 검정으로 번지므로)
        if st[2] == 0:
            이웃 = 멈춤[k - 1] if k > 0 and 멈춤[k - 1][2] > 0 else (멈춤[k + 1] if k + 1 < len(멈춤) else None)
            if 이웃:
                st[1] = 이웃[1]
    return {"ooxml각": (각 - 90) % 360, "멈춤": [(round(a, 4), c, al) for a, c, al in 멈춤]}


def 섞기(색: str, 알파: float, 바탕: str) -> str:
    """반투명 색을 바탕색 위에 섞은 불투명 색."""
    a = [int(색[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(바탕[i:i + 2], 16) for i in (0, 2, 4)]
    return "".join(f"{round(x * 알파 + y * (1 - 알파)):02X}" for x, y in zip(a, b))


def 그림자(s: str):
    """computed box-shadow 첫 그림자 → {'색','알파','dx','dy','흐림','퍼짐'}."""
    if not s or s == "none":
        return None
    첫 = _가르기(s)[0]
    cm = re.search(r"rgba?\([^)]*\)", 첫)
    색, 알 = css_색(cm[0]) if cm else ("000000", 1.0)
    수 = [float(x) for x in re.findall(r"(-?[\d.]+)px", 첫.replace(cm[0], "") if cm else 첫)]
    수 += [0.0] * (4 - len(수))
    if "inset" in 첫:
        return None
    return {"색": 색, "알파": 알, "dx": 수[0], "dy": 수[1], "흐림": 수[2], "퍼짐": 수[3]}


_변 = ["위", "오른쪽", "아래", "왼쪽"]


def 삼각형(상자):
    """CSS 테두리 삼각형(내용 크기 0 · 색 있는 변 하나 · 이웃 변 투명) → (가리키는 쪽, 색, 알파) 또는 None."""
    bw, bc = 상자["bw"], 상자["bc"]
    if abs(상자["w"] - (bw[1] + bw[3])) > 0.6 or abs(상자["h"] - (bw[0] + bw[2])) > 0.6:
        return None
    색칠 = [i for i in range(4) if bw[i] > 0 and css_색(bc[i])[1] > 0 and 상자["bs"][i] not in ("none", "hidden")]
    if len(색칠) != 1:
        return None
    i = 색칠[0]
    반대 = {0: "아래", 1: "왼쪽", 2: "위", 3: "오른쪽"}[i]
    색, 알 = css_색(bc[i])
    return (반대, 색, 알)


def cover_자르기(nw, nh, w, h, 보임=None, 위치=(0.5, 0.5)):
    """object-fit: cover — 원본(nw×nh)을 상자(w×h)에 채운 뒤 보이는 칸(상자 기준 x,y,w,h)의 자르기 비율(왼 위 오 아래)."""
    s = max(w / nw, h / nh)
    dw, dh = nw * s, nh * s
    ox, oy = (w - dw) * 위치[0], (h - dh) * 위치[1]
    bx, by, bw, bh = 보임 if 보임 else (0, 0, w, h)
    return ((bx - ox) / dw, (by - oy) / dh, (ox + dw - (bx + bw)) / dw, (oy + dh - (by + bh)) / dh)


def 글꼴(굵기) -> tuple[str, str, bool]:
    """CSS 굵기 → (latin 글꼴, ea 글꼴, 굵게). 400 · 700 은 테마 글꼴(Pretendard) · 나머지는 굵기 이름 글꼴."""
    w = int(round(float(굵기) / 100.0)) * 100
    if w in (400,) or w < 100:
        return ("+mn-lt", "+mn-ea", False)
    if w == 700:
        return ("+mn-lt", "+mn-ea", True)
    이름 = _굵기_글꼴.get(w, 글꼴_이름)
    return (이름, 이름, False)


def 글상자_배치(줄들, 정렬: str, 줄높이, 가운데: bool = True):
    """줄(무대 px: l·r·t·b·base·fs) → 글상자 x·y·w·h · 줄 간격 · 내어쓰기(marL·indent) · 세로 맞춤.

    한 줄(가운데=True) = 100% 줄 간격(간격 None) + 세로 가운데, 브라우저 글자 상자(t~b) 가운데에 맞춘다 —
    정확 줄 간격의 첫 기준선 자리는 프로그램마다 달라(LibreOffice 실측 아래_비율 ≠ PowerPoint) 원 안 숫자가 위로 떴다.
    Pretendard 는 hhea · typo · win 올림·내림이 같고 줄 틈이 0 이라 가운데 맞춤은 어느 프로그램에서나 같다."""
    bases = [z["base"] for z in 줄들]
    if len(줄들) >= 2:
        간격 = statistics.median([b - a for a, b in zip(bases, bases[1:])])
    else:
        간격 = 줄높이 or 1.193 * 줄들[0]["fs"]
    왼 = min(z["l"] for z in 줄들)
    오 = max(z["r"] for z in 줄들)
    marL = indent = 0
    if 정렬 == "l" and len(줄들) >= 2:
        첫, 나머지 = 줄들[0]["l"], statistics.median([z["l"] for z in 줄들[1:]])
        왼 = min(첫, 나머지)
        marL, indent = 나머지 - 왼, 첫 - 나머지
    폭 = (오 - 왼) * (1 + 여유) + 8
    if 정렬 == "c":
        x = (왼 + 오) / 2 - 폭 / 2
    elif 정렬 == "r":
        x = 오 - 폭
    else:
        x = 왼
    z = 줄들[0]
    if 가운데 and len(줄들) == 1 and "t" in z and "b" in z:
        높이 = z["b"] - z["t"]
        return {"x": x, "y": z["t"], "w": 폭, "h": 높이, "간격": None, "marL": marL, "indent": indent, "세로": "ctr"}
    y = z["base"] - 간격 + 아래_비율 * z["fs"]
    return {"x": x, "y": y, "w": 폭, "h": 간격 * len(줄들), "간격": 간격, "marL": marL, "indent": indent, "세로": "t"}


def 구역_이름들(장들) -> list[str]:
    """장마다 PowerPoint 구역 이름 — 간지의 번호 · 제목 글을 그대로 읽는다(장 구성이 바뀌어도 고정 표를 고치지 않게) · 부록부터는 「부록」."""
    이름들, 현재 = [], "시작"
    for 장 in 장들:
        if 장["kind"] == "간지":
            글 = {}
            for it in 장["items"]:
                if it["kind"] == "text":
                    for 쪽 in ("divider-num", "divider-title"):
                        if 쪽 in it["이름"]:
                            글[쪽] = "".join(r[1] for z in it["줄"] for r in z["runs"]).strip()
            if 글:
                현재 = " ".join(x for x in (글.get("divider-num"), 글.get("divider-title")) if x)
        elif 장["kind"] == "부록":
            현재 = "부록"
        이름들.append(현재)
    return 이름들


def 가운데_상자(it, 상자들):
    """한 줄 글이 같은 요소의 꾸밈 상자(원 · 알약) 가운데에 놓였으면 그 상자 — 아니면 None.
    원 안 숫자처럼 브라우저가 가운데에 둔 글은 상자 폭 전체에 가운데 정렬로 넣어 좌우도 어긋나지 않게 한다."""
    if len(it["줄"]) != 1:
        return None
    z = it["줄"][0]
    cx, cy = (z["l"] + z["r"]) / 2, (z["t"] + z["b"]) / 2
    맞음 = [b for b in 상자들 if b.get("kind") == "box" and b["이름"] == it["이름"]
          and abs(b["x"] + b["w"] / 2 - cx) <= 1.5 and abs(b["y"] + b["h"] / 2 - cy) <= 1.5]
    return min(맞음, key=lambda b: b["w"] * b["h"]) if 맞음 else None


# ── 브라우저 측정 ─────────────────────────────────────────

측정_JS = r"""
() => {
  const stage = document.querySelector('.stage');
  const SR = stage.getBoundingClientRect();
  const K = 1920 / SR.width;
  const slide = document.querySelector('.slide.active');
  const R = r => ({x: (r.left - SR.left) * K, y: (r.top - SR.top) * K, w: r.width * K, h: r.height * K});
  const 경고 = [];
  // ① 가상 요소(::before · ::after)를 실제 span 으로 — 계산된 스타일을 그대로 옮기고 가상 요소는 끈다
  if (!document.getElementById('__np')) {
    const st = document.createElement('style'); st.id = '__np';
    st.textContent = '.__nb::before{content:none!important}.__na::after{content:none!important}';
    document.head.appendChild(st);
  }
  for (const el of [...slide.querySelectorAll('*')]) {
    if (el instanceof SVGElement || el.dataset.pseudo) continue;
    for (const [ps, cls, 앞] of [['::before', '__nb', true], ['::after', '__na', false]]) {
      const cs = getComputedStyle(el, ps);
      const c = cs.content;
      if (!c || c === 'none' || c === 'normal' || cs.display === 'none') continue;
      const sp = document.createElement('span');
      for (let i = 0; i < cs.length; i++) sp.style.setProperty(cs[i], cs.getPropertyValue(cs[i]));
      const m = c.match(/^"([\s\S]*)"$/) || c.match(/^'([\s\S]*)'$/);
      if (!m && c !== '""') 경고.push('가상 요소 내용 못 읽음: ' + c);
      sp.textContent = m ? m[1].replace(/\\([0-9a-fA-F]{1,6})\s?/g, (_, h) => String.fromCodePoint(parseInt(h, 16))) : '';
      sp.dataset.pseudo = ps;
      el.classList.add(cls);
      if (앞) el.insertBefore(sp, el.firstChild); else el.appendChild(sp);
    }
  }
  // ② 회전 — 회전을 잠시 풀고 재서(글자 줄을 바로 잡으려고) 무리 중심 · 각도를 기록
  const 회전 = new Map();
  for (const el of [slide, ...slide.querySelectorAll('*')]) {
    if (el instanceof SVGElement && !(el instanceof SVGSVGElement)) continue;
    const t = getComputedStyle(el).transform;
    const m = t && t.match(/^matrix\(([^)]+)\)$/);
    if (!m) continue;
    const [a, b, c, d, e, f] = m[1].split(',').map(Number);
    const 각 = Math.atan2(b, a) * 180 / Math.PI;
    if (Math.abs(각) < 0.5) continue;
    el.style.transform = `matrix(1,0,0,1,${e},${f})`;
    회전.set(el, 각);
  }
  for (const [el, 각] of 회전) { const r = R(el.getBoundingClientRect()); 회전.set(el, {각, cx: r.x + r.w / 2, cy: r.y + r.h / 2}); }

  const items = []; let 순 = 0;
  const 글꼴표 = [], 글꼴키 = new Map();
  const 투명 = c => !c || c === 'transparent' || /rgba\([^)]*,\s*0\)$/.test(c);
  const 꾸밈 = cs => !투명(cs.backgroundColor) || (cs.backgroundImage !== 'none' && !글자배경(cs)) || cs.boxShadow !== 'none' ||
    [0, 1, 2, 3].some(i => parseFloat(cs[['borderTopWidth', 'borderRightWidth', 'borderBottomWidth', 'borderLeftWidth'][i]]) > 0 &&
      !['none', 'hidden'].includes(cs[['borderTopStyle', 'borderRightStyle', 'borderBottomStyle', 'borderLeftStyle'][i]]) &&
      !투명(cs[['borderTopColor', 'borderRightColor', 'borderBottomColor', 'borderLeftColor'][i]]));
  function 글자배경(cs) { return cs.backgroundClip === 'text' || cs.webkitBackgroundClip === 'text'; }
  const 대치 = el => el instanceof HTMLImageElement || el instanceof HTMLCanvasElement || el instanceof SVGSVGElement || el.tagName === 'VIDEO';
  function 흐름(el, cs) {   // 부모 글 흐름에 들어가는 요소(인라인 · 꾸밈 없는 인라인 블록)
    if (대치(el) || el instanceof SVGElement) return false;
    if (el.tagName === 'BR') return true;
    if (!cs.display.startsWith('inline')) return false;
    if (cs.position === 'absolute' || cs.position === 'fixed' || 회전.has(el)) return false;
    if (cs.display !== 'inline') {
      if (꾸밈(cs)) return false;
      for (const c of el.children) { const ccs = getComputedStyle(c); if (ccs.display !== 'none' && !흐름(c, ccs)) return false; }
    }
    return true;
  }
  const 불투명 = new Map();
  function 누적(el) {
    if (불투명.has(el)) return 불투명.get(el);
    const p = el === slide ? 1 : 누적(el.parentElement);
    const v = p * parseFloat(getComputedStyle(el).opacity);
    불투명.set(el, v); return v;
  }
  function 무리(el) {           // 가장 가까운 회전 조상
    for (let e = el; e && e !== slide.parentElement; e = e.parentElement) if (회전.has(e)) return 회전.get(e);
    return null;
  }
  function 층(el) {             // 가장 바깥의 z-index(없으면 0)
    let z = 0;
    for (let e = el; e && e !== slide; e = e.parentElement) { const v = getComputedStyle(e).zIndex; if (v !== 'auto') z = parseInt(v); }
    return z;
  }
  const 애니 = el => { const a = el.closest && el.closest('[data-anim]'); return a ? a.dataset.anim : null; };   // 본선판 — data-anim 묶음 번호(설계서 §20)
  const 공통 = el => ({순: 순++, z: 층(el), 회: 무리(el), anim: 애니(el), 이름: el.tagName.toLowerCase() + (typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\s+/).join('.') : '')});
  function 글꼴_번호(el) {
    const cs = getComputedStyle(el);
    let 그라 = null, 그림자 = null;
    for (let e = el; e && e !== slide; e = e.parentElement) {
      const ecs = getComputedStyle(e);
      if (!그라 && 글자배경(ecs) && ecs.backgroundImage.includes('gradient')) 그라 = ecs.backgroundImage;
      if (!그림자 && ecs.filter && ecs.filter.includes('drop-shadow')) 그림자 = ecs.filter;
      if (흐름(e, ecs) === false && e !== el) break;
    }
    let 색 = cs.color;
    const 채움 = cs.webkitTextFillColor;
    if (채움 && !투명(채움) && 채움 !== cs.color) 색 = 채움;
    const st = {ff: cs.fontFamily, fs: parseFloat(cs.fontSize), fw: cs.fontWeight, it: cs.fontStyle === 'italic',
      col: 색, op: 누적(el), ls: cs.letterSpacing === 'normal' ? 0 : parseFloat(cs.letterSpacing),
      ul: cs.textDecorationLine.includes('underline'), va: cs.verticalAlign, grad: (투명(채움) || 투명(cs.color)) ? 그라 : null, sh: 그림자};
    const key = JSON.stringify(st);
    if (!글꼴키.has(key)) { 글꼴키.set(key, 글꼴표.length); 글꼴표.push(st); }
    return 글꼴키.get(key);
  }
  function 흐름_글(el, out) {
    for (const n of el.childNodes) {
      if (n.nodeType === 3) out.push(n);
      else if (n.nodeType === 1) {
        const ccs = getComputedStyle(n);
        if (ccs.display === 'none' || ccs.visibility === 'hidden') continue;
        if (흐름(n, ccs)) 흐름_글(n, out);
      }
    }
    return out;
  }
  function 모든_글(el, out) {   // 표 칸 — 안쪽 블록 요소의 글까지(칸 하나 = 글상자 하나)
    for (const n of el.childNodes) {
      if (n.nodeType === 3) out.push(n);
      else if (n.nodeType === 1) { const ccs = getComputedStyle(n); if (ccs.display !== 'none' && ccs.visibility !== 'hidden') 모든_글(n, out); }
    }
    return out;
  }
  const 뒤흐림 = [...slide.querySelectorAll('*')].filter(e => (getComputedStyle(e).backdropFilter || '').includes('blur'))
    .filter(e => !(getComputedStyle(e).backfaceVisibility === 'hidden' && /^matrix3d\(-1,/.test(getComputedStyle(e).transform)))
    .map(e => { const cs = getComputedStyle(e); return {...R(e.getBoundingClientRect()), 흐림: parseFloat(cs.backdropFilter.match(/blur\(([\d.]+)px/)[1]),
      채도: parseFloat((cs.backdropFilter.match(/saturate\(([\d.]+)\)/) || [0, 1])[1]), 둥: parseFloat(cs.borderTopLeftRadius) || 0}; });
  const rg = document.createRange();
  function 줄들(노드들) {
    const 글자 = [];
    for (const n of 노드들) {
      const p = n.parentElement, si = 글꼴_번호(p), pcs = getComputedStyle(p);
      const 대문자 = pcs.textTransform === 'uppercase';
      const t = n.textContent;
      for (let i = 0; i < t.length; i++) {
        let j = i + 1;
        const cc = t.charCodeAt(i);
        if (cc >= 0xD800 && cc <= 0xDBFF) j = i + 2;
        rg.setStart(n, i); rg.setEnd(n, j);
        const rs = rg.getClientRects();
        const ch = t.slice(i, j);
        i = j - 1;
        if (!rs.length) continue;
        const r = R(rs[0]);
        if (r.w === 0 && r.h === 0) continue;
        글자.push({c: 대문자 ? ch.toUpperCase() : ch.replace(/[\n\t\r]/g, ' '), x: r.x, y: r.y, w: r.w, h: r.h, si, fs: 글꼴표[si].fs});
      }
    }
    const out = []; let cur = null;
    for (const g of 글자) {
      if (cur) {
        const 겹 = Math.min(cur.b, g.y + g.h) - Math.max(cur.t, g.y);
        if (겹 > 0.5 * Math.min(g.h, cur.b - cur.t) && g.x >= cur.끝 - Math.max(2, g.w * 0.6)) {
          cur.글.push(g); cur.t = Math.min(cur.t, g.y); cur.b = Math.max(cur.b, g.y + g.h); cur.끝 = g.x + g.w; continue;
        }
      }
      cur = {t: g.y, b: g.y + g.h, 끝: g.x + g.w, 글: [g]}; out.push(cur);
    }
    const 결과 = [];
    for (const z of out) {
      let a = 0, b = z.글.length;
      while (a < b && /^\s$/.test(z.글[a].c)) a++;
      while (b > a && /^\s$/.test(z.글[b - 1].c)) b--;
      const 글 = z.글.slice(a, b);
      if (!글.length) continue;
      const runs = []; let 틈 = [];
      for (let k = 0; k < 글.length; k++) {
        const g = 글[k];
        if (k > 0) {
          const 앞 = 글[k - 1], 사이 = g.x - (앞.x + 앞.w);
          if (사이 > 2) 틈.push([k, 사이]);   // 여백 · 칸 사이(margin · gap) — 앞 글자 자간으로 옮긴다
        }
        if (runs.length && runs[runs.length - 1][0] === g.si) runs[runs.length - 1][1] += g.c;
        else runs.push([g.si, g.c]);
      }
      const 기준 = 글.filter(g => !/\s/.test(g.c)).map(g => g.y + 0.9517 * g.fs).sort((p, q) => p - q);
      결과.push({l: 글[0].x, r: 글[글.length - 1].x + 글[글.length - 1].w, t: z.t, b: z.b,
        base: 기준[Math.floor(기준.length / 2)], fs: Math.max(...글.map(g => g.fs)), runs, 틈});
    }
    return 결과;
  }
  function 정렬(cs) { const a = cs.textAlign; return a === 'center' ? 'c' : (a === 'right' || a === 'end') ? 'r' : 'l'; }
  function 줄높이(cs) { return cs.lineHeight === 'normal' ? null : parseFloat(cs.lineHeight); }

  function 상자(el, cs, r) {
    const bw = ['Top', 'Right', 'Bottom', 'Left'].map(s => parseFloat(cs['border' + s + 'Width']));
    const bc = ['Top', 'Right', 'Bottom', 'Left'].map(s => cs['border' + s + 'Color']);
    const bs = ['Top', 'Right', 'Bottom', 'Left'].map(s => cs['border' + s + 'Style']);
    const rad = ['TopLeft', 'TopRight', 'BottomRight', 'BottomLeft'].map(s => cs['border' + s + 'Radius']);
    return {kind: 'box', ...r, bg: cs.backgroundColor, bi: 글자배경(cs) ? 'none' : cs.backgroundImage, bsz: cs.backgroundSize,
      bw, bc, bs, rad, sh: cs.boxShadow, op: 누적(el), ...공통(el)};
  }
  function 꾸밈_내기(el, cs) {
    if (cs.visibility === 'hidden' || !꾸밈(cs)) return;
    if (cs.display === 'inline') { for (const fr of el.getClientRects()) items.push(상자(el, cs, R(fr))); return; }
    items.push(상자(el, cs, R(el.getBoundingClientRect())));
  }
  function 글_내기(el, cs) {
    const z = 줄들(흐름_글(el, []));
    if (!z.length) return;
    items.push({kind: 'text', 줄: z, 정렬: 정렬(cs), lh: 줄높이(cs), wm: cs.writingMode, ...공통(el)});
  }
  function svg_내기(el) {
    const r = R(el.getBoundingClientRect());
    if (r.w < 1 || r.h < 1) return;
    const 복 = el.cloneNode(true);
    const 원 = [el, ...el.querySelectorAll('*')], 사 = [복, ...복.querySelectorAll('*')];
    const 속 = ['fill', 'fill-opacity', 'fill-rule', 'stroke', 'stroke-width', 'stroke-opacity', 'stroke-linecap', 'stroke-linejoin',
      'stroke-dasharray', 'stroke-dashoffset', 'stroke-miterlimit', 'opacity', 'visibility', 'display', 'marker-start', 'marker-mid', 'marker-end'];
    const 글들 = [];
    원.forEach((o, i) => {
      const ocs = getComputedStyle(o);
      사[i].removeAttribute('class');
      사[i].setAttribute('style', 속.map(p => `${p}:${ocs.getPropertyValue(p)}`).join(';') + (i === 0 ? ';opacity:1' : ''));
      if (o.tagName === 'text' && ocs.display !== 'none') 글들.push([o, 사[i]]);
    });
    const 그림자리 = {kind: 'svg', ...r, op: 누적(el), ...공통(el)};
    items.push(그림자리);
    for (const [o, c] of 글들) {
      const rr = R(o.getBoundingClientRect());
      const ocs = getComputedStyle(o);
      const 배 = o.getScreenCTM() ? o.getScreenCTM().a * K : 1;
      const fs = parseFloat(ocs.fontSize) * 배;
      const 고 = {ff: ocs.fontFamily, fs, fw: ocs.fontWeight, it: false, col: ocs.fill, op: 누적(el) * parseFloat(ocs.opacity),
        ls: 0, ul: false, va: 'baseline', grad: null, sh: null};
      const key = JSON.stringify(고);
      if (!글꼴키.has(key)) { 글꼴키.set(key, 글꼴표.length); 글꼴표.push(고); }
      const a = ocs.textAnchor;
      items.push({kind: 'text', 줄: [{l: rr.x, r: rr.x + rr.w, t: rr.y, b: rr.y + rr.h, base: rr.y + 0.9517 * fs, fs, runs: [[글꼴키.get(key), o.textContent.trim()]], 틈: []}],
        정렬: a === 'middle' ? 'c' : a === 'end' ? 'r' : 'l', lh: null, wm: 'horizontal-tb', svg글: true, ...공통(el)});
      c.remove();
    }
    복.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
    복.setAttribute('width', r.w); 복.setAttribute('height', r.h);
    그림자리.svg = new XMLSerializer().serializeToString(복);
  }
  function 잘림(el) {           // 조상 overflow 로 보이는 칸 · 그 조상의 둥근 모서리
    let r = el.getBoundingClientRect(), 칸 = {l: r.left, t: r.top, r: r.right, b: r.bottom}, 둥 = 0, 첫 = null;
    for (let a = el.parentElement; a && a !== slide; a = a.parentElement) {
      const acs = getComputedStyle(a);
      if (acs.overflowX === 'visible' && acs.overflowY === 'visible') continue;
      const ar = a.getBoundingClientRect();
      칸 = {l: Math.max(칸.l, ar.left), t: Math.max(칸.t, ar.top), r: Math.min(칸.r, ar.right), b: Math.min(칸.b, ar.bottom)};
      if (!첫) { 첫 = a; 둥 = parseFloat(acs.borderTopLeftRadius) || 0; }
    }
    return {보임: R({left: 칸.l, top: 칸.t, width: Math.max(0, 칸.r - 칸.l), height: Math.max(0, 칸.b - 칸.t)}), 둥};
  }
  function 그림_내기(el, cs) {
    const r = R(el.getBoundingClientRect());
    const 잘 = 잘림(el);
    items.push({kind: 'img', ...r, src: decodeURIComponent(el.currentSrc || el.src), nw: el.naturalWidth, nh: el.naturalHeight,
      fit: cs.objectFit, pos: cs.objectPosition, 보임: 잘.보임, 둥: parseFloat(cs.borderTopLeftRadius) || 잘.둥, filter: cs.filter,
      op: 누적(el), ...공통(el)});
  }
  function 영상_첫화면(el, cs) {
    const r = R(el.getBoundingClientRect());
    items.push({kind: 'img', ...r, src: decodeURIComponent(new URL(el.poster, location.href).href), nw: r.w, nh: r.h,
      fit: 'fill', pos: cs.objectPosition, 보임: 잘림(el).보임, 둥: parseFloat(cs.borderTopLeftRadius) || 0, filter: 'none',
      op: 누적(el), ...공통(el)});
  }
  function 표_내기(el) {
    const 칸들 = [];
    for (const tr of el.rows) {
      const trcs = getComputedStyle(tr), 구역 = getComputedStyle(tr.parentElement);
      for (const td of tr.cells) {
        const cs = getComputedStyle(td);
        const bg = !투명(cs.backgroundColor) ? cs.backgroundColor : !투명(trcs.backgroundColor) ? trcs.backgroundColor : 구역.backgroundColor;
        칸들.push({...R(td.getBoundingClientRect()), rs: td.rowSpan, cs: td.colSpan, bg, op: 누적(td),
          bw: ['Top', 'Right', 'Bottom', 'Left'].map(s => parseFloat(cs['border' + s + 'Width'])),
          bc: ['Top', 'Right', 'Bottom', 'Left'].map(s => cs['border' + s + 'Color']),
          bs: ['Top', 'Right', 'Bottom', 'Left'].map(s => cs['border' + s + 'Style']),
          pad: ['Top', 'Right', 'Bottom', 'Left'].map(s => parseFloat(cs['padding' + s])),
          va: cs.verticalAlign, 정렬: 정렬(cs), lh: 줄높이(cs), 줄: 줄들(모든_글(td, []))});
      }
    }
    items.push({kind: 'table', ...R(el.getBoundingClientRect()), 칸: 칸들, ...공통(el)});
  }
  function 걷기(el) {
    const cs = getComputedStyle(el);
    if (cs.display === 'none') return;
    if (cs.backfaceVisibility === 'hidden' && /^matrix3d\(-1,/.test(cs.transform)) return;   // 뒤집힌 뒷면
    if (누적(el) < 0.01) return;
    if (el instanceof SVGSVGElement) return svg_내기(el);
    if (el instanceof HTMLImageElement) return 그림_내기(el, cs);
    if (el.tagName === 'VIDEO') { if (el.poster) 영상_첫화면(el, cs); return; }   // 영상은 첫 화면 그림만(영상 파일은 PowerPoint 에서 넣는다 · 사용자 2026-10-17)
    if (el instanceof HTMLCanvasElement) { items.push({kind: 'canvas', ...R(el.getBoundingClientRect()), id: el.id, op: 누적(el), ...공통(el)}); return; }
    if (el.tagName === 'TABLE') { 꾸밈_내기(el, cs); return 표_내기(el); }
    if (el !== slide) 꾸밈_내기(el, cs);
    흐름_배경(el);                         // 인라인 배경은 글보다 먼저(아래)
    let 보냄 = cs.visibility === 'hidden';  // 글상자는 첫 글이 나오는 자리 순서로(자식 블록과 DOM 순서를 지킴)
    for (const n of el.childNodes) {
      if (n.nodeType === 3) { if (!보냄 && n.textContent.trim()) { 글_내기(el, cs); 보냄 = true; } continue; }
      if (n.nodeType !== 1) continue;
      const ccs = getComputedStyle(n);
      if (ccs.display === 'none') continue;
      if (흐름(n, ccs)) {
        if (!보냄 && 흐름_글(n, []).some(t => t.textContent.trim())) { 글_내기(el, cs); 보냄 = true; }
        흐름_안_블록(n);
      } else 걷기(n);
    }
  }
  function 흐름_배경(el) {
    for (const c of el.children) {
      const ccs = getComputedStyle(c);
      if (ccs.display !== 'none' && 흐름(c, ccs)) { 꾸밈_내기(c, ccs); 흐름_배경(c); }
    }
  }
  function 흐름_안_블록(el) {   // 흐름 요소 안의 흐름 밖 자식(절대 위치 등)
    for (const c of el.children) {
      const ccs = getComputedStyle(c);
      if (ccs.display === 'none') continue;
      if (흐름(c, ccs)) 흐름_안_블록(c); else 걷기(c);
    }
  }
  const scs = getComputedStyle(slide);
  걷기(slide);
  return {id: slide.dataset.id, kind: slide.dataset.kind, bg: scs.backgroundColor, bgi: scs.backgroundImage, items, 글꼴: 글꼴표, 경고, 뒤흐림};
}
"""


def 측정(html: Path, 캔버스_기다림=3.0) -> list[dict]:
    from playwright.sync_api import sync_playwright
    장들 = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        pg.route(re.compile(r"^(https?|wss?|ftp):"), lambda route: route.abort())
        pg.goto(html.resolve().as_uri() + "?static=1")
        pg.wait_for_function("window.deck !== undefined")
        pg.evaluate("document.fonts.ready.then(() => 1)")
        for i in range(pg.evaluate("deck.count()")):
            pg.evaluate(f"deck.go({i})")
            장들.append(pg.evaluate(측정_JS))
        # 캔버스(인트로 물리 연출)는 정적 모드에서 그리지 않는다 — 보통 모드로 잠시 돌려 한 장면을 2배로 뜬다
        if any(it["kind"] == "canvas" for 장 in 장들 for it in 장["items"]):
            ctx = b.new_context(viewport={"width": 1920, "height": 1080}, device_scale_factor=2)
            pg2 = ctx.new_page()
            pg2.route(re.compile(r"^(https?|wss?|ftp):"), lambda route: route.abort())
            pg2.goto(html.resolve().as_uri())
            pg2.wait_for_timeout(int(캔버스_기다림 * 1000))
            그림 = pg2.evaluate("Object.fromEntries([...document.querySelectorAll('canvas')].map(c => [c.id, c.toDataURL('image/png')]))")
            for 장 in 장들:
                for it in 장["items"]:
                    if it["kind"] == "canvas":
                        it["data"] = 그림.get(it["id"])
            ctx.close()
        b.close()
    return 장들


def svg_png(svgs: list[tuple[str, float, float]], 배율=2) -> list[bytes]:
    """SVG 글을 투명 배경 PNG 로(2배)."""
    from playwright.sync_api import sync_playwright
    out = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 800, "height": 600}, device_scale_factor=배율)
        pg = ctx.new_page()
        for 글, w, h in svgs:
            pg.set_viewport_size({"width": max(1, math.ceil(w)), "height": max(1, math.ceil(h))})
            pg.set_content(f'<html><body style="margin:0;background:transparent">'
                           f'<div style="width:{w}px;height:{h}px">{글}</div></body></html>')
            pg.wait_for_timeout(50)
            out.append(pg.screenshot(omit_background=True, clip={"x": 0, "y": 0, "width": w, "height": h}))
        b.close()
    return out


def 뒤흐림_적용(png: bytes, 캔버스, 영역들) -> bytes:
    """backdrop-filter: blur() saturate() 를 캔버스 그림의 그 자리에만 — PPTX 에는 뒤흐림이 없다."""
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
    im = Image.open(io.BytesIO(png)).convert("RGBA")
    k = im.width / 캔버스["w"]
    for z in 영역들:
        x0, y0 = (z["x"] - 캔버스["x"]) * k, (z["y"] - 캔버스["y"]) * k
        box = tuple(int(round(v)) for v in (x0, y0, x0 + z["w"] * k, y0 + z["h"] * k))
        조각 = im.crop(box).filter(ImageFilter.GaussianBlur(z["흐림"] * k))
        if z.get("채도", 1) != 1:
            rgb = ImageEnhance.Color(조각.convert("RGB")).enhance(z["채도"]).convert("RGBA")
            rgb.putalpha(조각.getchannel("A"))
            조각 = rgb
        가면 = Image.new("L", 조각.size, 0)
        ImageDraw.Draw(가면).rounded_rectangle((0, 0, 조각.width - 1, 조각.height - 1), radius=z.get("둥", 0) * k, fill=255)
        im.paste(조각, box[:2], 가면)
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


# ── PPTX 쓰기 ────────────────────────────────────────────

def 애니_xml(묶음: list[list[int]], 간격: int = 400, 길이: int = 400) -> str:
    """장에 들어오면 저절로(앞 효과 다음) 묶음마다 차례대로 나타나는(페이드) 시간표 — p:timing 한 덩어리.
    묶음 하나 = 함께 나타나는 도형 id 목록 · 묶음 사이 = 간격 ms."""
    n = [2]

    def 새():
        n[0] += 1
        return n[0]
    묶음_xml = []
    for k, ids in enumerate(묶음):
        효과 = []
        for j, sid in enumerate(ids):
            a, b, c = 새(), 새(), 새()
            종류 = "afterEffect" if j == 0 else "withEffect"
            효과.append(
                f'<p:par><p:cTn id="{a}" presetID="10" presetClass="entr" presetSubtype="0" fill="hold" grpId="0" nodeType="{종류}">'
                f'<p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>'
                f'<p:set><p:cBhvr><p:cTn id="{b}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>'
                f'<p:tgtEl><p:spTgt spid="{sid}"/></p:tgtEl><p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst>'
                f'</p:cBhvr><p:to><p:strVal val="visible"/></p:to></p:set>'
                f'<p:animEffect transition="in" filter="fade"><p:cBhvr><p:cTn id="{c}" dur="{길이}"/>'
                f'<p:tgtEl><p:spTgt spid="{sid}"/></p:tgtEl></p:cBhvr></p:animEffect></p:childTnLst></p:cTn></p:par>')
        묶음_xml.append(f'<p:par><p:cTn id="{새()}" fill="hold"><p:stCondLst><p:cond delay="{k * 간격}"/></p:stCondLst>'
                      f'<p:childTnLst>{"".join(효과)}</p:childTnLst></p:cTn></p:par>')
    바깥 = 새()
    본 = (f'<p:par><p:cTn id="{바깥}" fill="hold"><p:stCondLst><p:cond delay="indefinite"/>'
         f'<p:cond evt="onBegin" delay="0"><p:tn val="2"/></p:cond></p:stCondLst>'
         f'<p:childTnLst>{"".join(묶음_xml)}</p:childTnLst></p:cTn></p:par>')
    빌드 = "".join(f'<p:bldP spid="{sid}" grpId="0"/>' for ids in 묶음 for sid in ids)
    return (f'<p:timing xmlns:p="{P_NS}"><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot">'
            f'<p:childTnLst><p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq">'
            f'<p:childTnLst>{본}</p:childTnLst></p:cTn>'
            f'<p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
            f'<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst>'
            f'</p:seq></p:childTnLst></p:cTn></p:par></p:tnLst><p:bldLst>{빌드}</p:bldLst></p:timing>')


def 애니_넣기(slide, 묶음: list[list[int]], 전환: bool = False):
    """장 넘김(페이드) · 차례대로 나타나기를 장 XML 에 넣는다 — 순서 cSld → clrMapOvr → transition → timing(PresentationML)."""
    from lxml import etree
    sld = slide._element
    for 옛 in sld.findall(f"{{{P_NS}}}transition") + sld.findall(f"{{{P_NS}}}timing"):
        sld.remove(옛)
    뒤 = sld.find(f"{{{P_NS}}}clrMapOvr")
    if 뒤 is None:
        뒤 = sld.find(f"{{{P_NS}}}cSld")
    if 묶음 and any(묶음):
        뒤.addnext(etree.fromstring(애니_xml([g for g in 묶음 if g])))
    if 전환:
        뒤.addnext(etree.fromstring(f'<p:transition xmlns:p="{P_NS}" spd="med"><p:fade/></p:transition>'))


def _xml(조각: str):
    from lxml import etree
    return etree.fromstring(
        '<r xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">' + 조각 + "</r>")[0]


def _색_xml(hexv: str, 알파: float = 1.0) -> str:
    알 = f'<a:alpha val="{int(round(max(0, min(1, 알파)) * 100000))}"/>' if 알파 < 0.999 else ""
    이름 = 테마_색(hexv)
    if 이름:
        return f'<a:schemeClr val="{이름}">{알}</a:schemeClr>'
    return f'<a:srgbClr val="{hexv}">{알}</a:srgbClr>'


def _채움_xml(색=None, 알파=1.0, 그라=None, 투명도=1.0) -> str:
    if 그라:
        gs = "".join(f'<a:gs pos="{int(round(p * 100000))}">{_색_xml(c, a * 투명도)}</a:gs>' for p, c, a in 그라["멈춤"])
        return (f'<a:gradFill rotWithShape="1"><a:gsLst>{gs}</a:gsLst>'
                f'<a:lin ang="{int(round(그라["ooxml각"] * 60000))}" scaled="0"/></a:gradFill>')
    if 색 is None or 알파 * 투명도 <= 0.001:
        return "<a:noFill/>"
    return f"<a:solidFill>{_색_xml(색, 알파 * 투명도)}</a:solidFill>"


def _그림자_xml(sh, 투명도=1.0) -> str:
    if not sh or sh["알파"] * 투명도 <= 0.001:
        return ""
    거리 = math.hypot(sh["dx"], sh["dy"])
    방향 = (math.degrees(math.atan2(sh["dy"], sh["dx"])) % 360) if 거리 else 90
    return (f'<a:effectLst><a:outerShdw blurRad="{px_emu(sh["흐림"])}" dist="{px_emu(거리)}" dir="{int(방향 * 60000)}" '
            f'algn="ctr" rotWithShape="0">{_색_xml(sh["색"], sh["알파"] * 투명도)}</a:outerShdw></a:effectLst>')


def _drop_shadow(filter_s: str):
    m = re.search(r"drop-shadow\((rgba?\([^)]*\))\s+(-?[\d.]+)px\s+(-?[\d.]+)px\s+(-?[\d.]+)px\)", filter_s or "")
    if not m:
        return None
    색, 알 = css_색(m[1])
    return {"색": 색, "알파": 알, "dx": float(m[2]), "dy": float(m[3]), "흐림": float(m[4]), "퍼짐": 0.0}


def _반지름(값: str, w: float, h: float) -> float:
    v = (값 or "0").split()[0]
    if v.endswith("%"):
        return float(v[:-1]) / 100 * min(w, h)
    try:
        return float(v.replace("px", ""))
    except ValueError:
        return 0.0


class 만들기:
    def __init__(self, 기준: Path):
        from pptx import Presentation
        self.기준 = 기준                    # 작업본 index.html 이 있는 폴더(그림 경로 풀기)
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = px_emu(1920), px_emu(1080)
        self.빈판 = self.prs.slide_layouts[6]
        self.보고 = {"PNG": [], "경고": [], "SVG": 0, "그림": 0, "표": 0, "차트": 0, "글상자": 0, "도형": 0, "애니 장": 0}
        self._애니 = []                      # (장, {data-anim 번호: [도형 요소]})
        self.전환 = False                    # True = 모든 장에 페이드 장 넘김(--전환)
        self._svg_대기 = []                  # (그림 도형, svg 글, w, h)
        self._뒤흐림 = []
        self._바탕 = None
        self._테마_틀()

    # 테마 · 틀
    def _테마_틀(self):
        from lxml import etree
        master = self.prs.slide_masters[0]
        theme_part = next(r.target_part for r in master.part.rels.values() if r.reltype.endswith("/theme"))
        th = etree.fromstring(theme_part.blob)
        a = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
        th.set("name", 테마_이름)
        cs = th.find(f"{a}themeElements/{a}clrScheme")
        cs.set("name", 테마_이름)
        for k, v in 테마.items():
            el = cs.find(f"{a}{k}")
            for c in list(el):
                el.remove(c)
            etree.SubElement(el, f"{a}srgbClr").set("val", v)
        fs = th.find(f"{a}themeElements/{a}fontScheme")
        fs.set("name", 테마_이름)
        for 쪽 in ("majorFont", "minorFont"):
            f = fs.find(f"{a}{쪽}")
            f.find(f"{a}latin").set("typeface", 글꼴_이름)
            f.find(f"{a}ea").set("typeface", 글꼴_이름)
            f.find(f"{a}cs").set("typeface", 글꼴_이름)
            for 언어 in f.findall(f"{a}font"):
                if 언어.get("script") == "Hang":
                    언어.set("typeface", 글꼴_이름)
        theme_part._blob = etree.tostring(th, xml_declaration=True, encoding="UTF-8", standalone=True)
        # 틀 배경 = 크림 · 4:3 기본 틀의 자리 표시자를 16:9 폭으로
        master.background.fill.solid()
        master.background.fill.fore_color.rgb = __import__("pptx.dml.color", fromlist=["RGBColor"]).RGBColor.from_string(테마["lt2"])
        배 = 1920 * EMU_PX / 9144000
        for 틀 in [master, *self.prs.slide_layouts]:
            for sh in 틀.placeholders:
                if sh.left is not None:
                    sh.left, sh.width = int(sh.left * 배), int(sh.width * 배)

    def _모양_정리(self, shape):
        """python-pptx 자동 도형의 테마 양식(p:style — 그림자 · 선)을 떼어 내 명시한 값만 남긴다."""
        st = shape._element.find("{http://schemas.openxmlformats.org/presentationml/2006/main}style")
        if st is not None:
            shape._element.remove(st)

    def _spPr_채움선(self, shape, 채움: str, 선: str = "<a:ln><a:noFill/></a:ln>", 효과: str = ""):
        spPr = shape._element.spPr
        for tag in ("noFill", "solidFill", "gradFill", "blipFill", "pattFill", "grpFill", "ln", "effectLst"):
            for c in spPr.findall("{http://schemas.openxmlformats.org/drawingml/2006/main}" + tag):
                spPr.remove(c)
        geom_idx = len(spPr)
        for i, c in enumerate(spPr):
            if c.tag.endswith("prstGeom") or c.tag.endswith("custGeom"):
                geom_idx = i + 1
        for 조각 in reversed([채움, 선, 효과]):
            if 조각:
                spPr.insert(geom_idx, _xml(조각))

    def _회전(self, shape, it, x, y, w, h):
        회 = it.get("회")
        if not 회:
            return
        cx, cy = x + w / 2, y + h / 2
        각 = math.radians(회["각"])
        dx, dy = cx - 회["cx"], cy - 회["cy"]
        ncx = 회["cx"] + dx * math.cos(각) - dy * math.sin(각)
        ncy = 회["cy"] + dx * math.sin(각) + dy * math.cos(각)
        shape.left, shape.top = px_emu(ncx - w / 2), px_emu(ncy - h / 2)
        shape.rotation = 회["각"] % 360

    # 도형
    def 도형(self, slide, it):
        from pptx.enum.shapes import MSO_SHAPE
        x, y, w, h = it["x"], it["y"], it["w"], it["h"]
        if w < 0.5 and h < 0.5:
            return
        op = it["op"]
        tri = 삼각형(it)
        if tri:
            쪽, 색, 알 = tri
            sh = slide.shapes.add_shape(MSO_SHAPE.ISOSCELES_TRIANGLE, px_emu(x), px_emu(y), px_emu(w), px_emu(h))
            # 위를 가리키는 이등변 삼각형을 돌린다 — 오른쪽/왼쪽은 폭·높이를 바꿔 그린 뒤 90° 돌림
            if 쪽 in ("오른쪽", "왼쪽"):
                sh.left, sh.top = px_emu(x + w / 2 - h / 2), px_emu(y + h / 2 - w / 2)
                sh.width, sh.height = px_emu(h), px_emu(w)
                sh.rotation = 90 if 쪽 == "오른쪽" else 270
            elif 쪽 == "아래":
                sh.rotation = 180
            self._모양_정리(sh)
            self._spPr_채움선(sh, _채움_xml(색, 알, 투명도=op))
            sh.name = f"삼각형 {it['이름']}"
            self.보고["도형"] += 1
            return
        bg색, bg알 = css_색(it["bg"])
        그라 = 그라데이션(it["bi"]) if it["bi"] and it["bi"] != "none" else None
        if it["bi"] and it["bi"].count("linear-gradient(") >= 2 and it.get("bsz") not in (None, "auto", "auto auto"):
            return self.격자(slide, it)
        rad = [_반지름(v, w, h) for v in it["rad"]]
        sides = [(it["bw"][i], *css_색(it["bc"][i])) for i in range(4)]
        sides = [(bw if it["bs"][i] not in ("none", "hidden") else 0, c, a) for i, (bw, c, a) in enumerate(sides)]
        한결 = len({(round(s[0], 1), s[1], round(s[2], 2)) for s in sides}) == 1 and sides[0][0] > 0 and sides[0][2] > 0
        sh_ = 그림자(it["sh"])
        채움있음 = bg알 > 0 or 그라
        if not (채움있음 or 한결 or sh_ or any(s[0] > 0 and s[2] > 0 for s in sides)):
            return
        r = max(rad)
        모양 = MSO_SHAPE.RECTANGLE
        adj = None
        if r > 0.5:
            if abs(w - h) < 1 and r >= min(w, h) / 2 - 0.5:
                모양 = MSO_SHAPE.OVAL
            elif rad[0] == rad[1] and rad[2] == rad[3] == 0:
                모양, adj = MSO_SHAPE.ROUND_2_SAME_RECTANGLE, min(0.5, rad[0] / min(w, h))
            else:
                모양, adj = MSO_SHAPE.ROUNDED_RECTANGLE, min(0.5, r / min(w, h))
        if 채움있음 or 한결 or sh_:
            s = slide.shapes.add_shape(모양, px_emu(x), px_emu(y), px_emu(w), px_emu(h))
            self._모양_정리(s)
            if adj is not None:
                s.adjustments[0] = adj
            선 = "<a:ln><a:noFill/></a:ln>"
            if 한결:
                bw, c, a = sides[0]
                대시 = {"dashed": '<a:prstDash val="dash"/>', "dotted": '<a:prstDash val="sysDot"/>'}.get(it["bs"][0], "")
                선 = f'<a:ln w="{px_emu(bw)}"><a:solidFill>{_색_xml(c, a * op)}</a:solidFill>{대시}</a:ln>'
                # CSS 테두리는 상자 안쪽 · PPTX 선은 가장자리 가운데 — 선 두께 반만큼 안으로
                s.left, s.top = px_emu(x + bw / 2), px_emu(y + bw / 2)
                s.width, s.height = px_emu(max(0.5, w - bw)), px_emu(max(0.5, h - bw))
            self._spPr_채움선(s, _채움_xml(bg색 if bg알 > 0 else None, bg알, 그라, op), 선, _그림자_xml(sh_, op))
            s.name = f"도형 {it['이름']}"
            self._회전(s, it, x, y, w, h)
            self.보고["도형"] += 1
        if not 한결:   # 한쪽 테두리 — 그 변을 얇은 사각형으로
            for i, (bw, c, a) in enumerate(sides):
                if bw <= 0 or a <= 0:
                    continue
                bx, by, bw_, bh_ = [(x, y, w, bw), (x + w - bw, y, bw, h), (x, y + h - bw, w, bw), (x, y, bw, h)][i]
                s = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, px_emu(bx), px_emu(by), px_emu(bw_), px_emu(bh_))
                self._모양_정리(s)
                self._spPr_채움선(s, _채움_xml(c, a, 투명도=op))
                s.name = f"테두리 {_변[i]} {it['이름']}"
                self._회전(s, it, bx, by, bw_, bh_)
                self.보고["도형"] += 1

    def 격자(self, slide, it):
        """여러 겹 선형 그라데이션 + background-size = 격자 무늬(인트로 바탕) → 선 하나짜리 자유형 도형."""
        m = re.search(r"([\d.]+)px", it["bsz"])
        칸 = float(m[1]) if m else 57.6
        색, 알 = css_색(re.search(r"rgba?\([^)]*\)", it["bi"])[0])
        x, y, w, h = it["x"], it["y"], it["w"], it["h"]
        fb = slide.shapes.build_freeform(px_emu(x), px_emu(y), scale=1.0)
        k = 0.0
        while k <= w + 0.1:
            fb.move_to(px_emu(x + k), px_emu(y)); fb.add_line_segments([(px_emu(x + k), px_emu(y + h))], close=False)
            k += 칸
        k = 0.0
        while k <= h + 0.1:
            fb.move_to(px_emu(x), px_emu(y + k)); fb.add_line_segments([(px_emu(x + w), px_emu(y + k))], close=False)
            k += 칸
        s = fb.convert_to_shape()
        self._모양_정리(s)
        self._spPr_채움선(s, "<a:noFill/>", f'<a:ln w="{px_emu(1)}"><a:solidFill>{_색_xml(색, 알 * it["op"])}</a:solidFill></a:ln>')
        s.name = f"격자 {it['이름']}"
        self.보고["도형"] += 1

    # 글
    def _런(self, p, 글, st, 더_간격=0.0):
        from lxml import etree
        a = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
        r = etree.SubElement(p, f"{a}r")
        rPr = etree.SubElement(r, f"{a}rPr", lang="ko-KR", altLang="en-US", sz=str(int(round(px_pt(st["fs"]) * 100))), dirty="0")
        mono = re.search(r"Consolas|JetBrains|D2Coding|monospace", st["ff"])
        latin, ea, 굵 = 글꼴(st["fw"]) if not mono else ("Consolas", "+mn-ea", int(float(st["fw"])) >= 600)
        rPr.set("b", "1" if 굵 else "0")
        if st["it"]:
            rPr.set("i", "1")
        if st["ul"]:
            rPr.set("u", "sng")
        if st["ls"] or 더_간격:
            rPr.set("spc", str(int(round(px_pt(st["ls"] + 더_간격) * 100))))
        va = st.get("va") or "baseline"
        if va.endswith("px"):
            rPr.set("baseline", str(int(round(float(va[:-2]) / st["fs"] * 100000))))
        elif va == "super":
            rPr.set("baseline", "30000")
        elif va == "sub":
            rPr.set("baseline", "-25000")
        그라 = 그라데이션(st["grad"]) if st.get("grad") else None
        색, 알 = css_색(st["col"])
        if 0 < 알 < 1 and st["ls"] and not 그라 and self._바탕:
            # 자간 + 반투명 글자는 LibreOffice 가 자간 없는 폭에서 잘라 그린다 — 장 바탕에 미리 섞어 불투명으로
            색, 알 = 섞기(색, 알 * st["op"], self._바탕), 1.0
            st = dict(st, op=1)
        rPr.append(_xml(_채움_xml(색, 알, 그라, st["op"]) if (그라 or 알 > 0) else "<a:noFill/>"))
        if st.get("sh"):
            d = _drop_shadow(st["sh"])
            if d:
                rPr.append(_xml(_그림자_xml(d, st["op"])))
        for tag, face in (("latin", latin), ("ea", ea), ("cs", latin)):
            etree.SubElement(rPr, f"{a}{tag}", typeface=face)
        t = etree.SubElement(r, f"{a}t")
        t.text = 글
        if 글 != 글.strip():
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        return rPr

    def _문단(self, txBody, 줄들, 글꼴표, 정렬, 배치):
        from lxml import etree
        a = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
        for p in txBody.findall(f"{a}p"):
            txBody.remove(p)
        p = etree.SubElement(txBody, f"{a}p")
        pPr = etree.SubElement(p, f"{a}pPr", algn={"l": "l", "c": "ctr", "r": "r"}[정렬],
                               marL=str(px_emu(배치["marL"])), indent=str(px_emu(배치["indent"])))
        ln = etree.SubElement(pPr, f"{a}lnSpc")
        if 배치["간격"] is None:
            etree.SubElement(ln, f"{a}spcPct", val="100000")
        else:
            etree.SubElement(ln, f"{a}spcPts", val=str(int(round(px_pt(배치["간격"]) * 100))))
        for 태그 in ("spcBef", "spcAft"):
            etree.SubElement(etree.SubElement(pPr, f"{a}{태그}"), f"{a}spcPts", val="0")
        etree.SubElement(pPr, f"{a}buNone")
        마지막 = None
        for k, z in enumerate(줄들):
            if k > 0:
                br = etree.SubElement(p, f"{a}br")
                br.append(copy.deepcopy(마지막))
            틈 = {i: px for i, px in z.get("틈", [])}   # 글자 번호 → 그 앞의 틈(px)
            위치 = 0
            for si, 글 in z["runs"]:
                st = 글꼴표[si]
                조각 = ""
                for j, ch in enumerate(글):
                    if 위치 + j + 1 in 틈:   # 브라우저가 띄워 그린 틈(margin · gap) = 틈 앞 글자의 자간
                        if 조각:
                            마지막 = self._런(p, 조각, st)
                            조각 = ""
                        마지막 = self._런(p, ch, st, 틈[위치 + j + 1])
                    else:
                        조각 += ch
                if 조각:
                    마지막 = self._런(p, 조각, st)
                위치 += len(글)
        end = etree.SubElement(p, f"{a}endParaRPr", lang="ko-KR", altLang="en-US",
                               sz=마지막.get("sz") if 마지막 is not None else "1400", dirty="0")
        del end

    def 글상자(self, slide, it, 글꼴표):
        from pptx.enum.text import MSO_AUTO_SIZE, MSO_ANCHOR
        줄들 = it["줄"]
        세로 = it.get("wm", "").startswith("vertical")
        정렬 = "c" if 세로 else it["정렬"]
        배치 = 글상자_배치(줄들, 정렬, it.get("lh"), 가운데=not 세로)
        상자 = None if 세로 else 가운데_상자(it, self._상자들)
        if 상자:   # 원 안 숫자 — 상자 폭 전체에 가운데 정렬
            정렬 = "c"
            배치.update(x=상자["x"], w=상자["w"], marL=0, indent=0)
        if 세로:
            배치["marL"] = 배치["indent"] = 0
            글꼴표 = [dict(st, ls=0) for st in 글꼴표]   # 세로 쓰기의 자간은 줄 간격으로 이미 들어감
        tb = slide.shapes.add_textbox(px_emu(배치["x"]), px_emu(배치["y"]), px_emu(배치["w"]), px_emu(max(배치["h"], 1)))
        tf = tb.text_frame
        고정폭 = any(re.search(r"Consolas|JetBrains|D2Coding|monospace", 글꼴표[si]["ff"]) for z in 줄들 for si, _ in z["runs"])
        tf.word_wrap = len(줄들) > 1 and not 고정폭 and not 세로   # 한 줄 글은 다시 줄이 바뀌지 않게
        tf.auto_size = MSO_AUTO_SIZE.NONE
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE if 배치["세로"] == "ctr" else MSO_ANCHOR.TOP
        self._문단(tf._txBody, 줄들, 글꼴표, 정렬, 배치)
        tb.name = f"글 {it['이름']}"
        self._회전(tb, it, 배치["x"], 배치["y"], 배치["w"], 배치["h"])
        self.보고["글상자"] += 1
        for z in 줄들:
            if z.get("틈"):
                self.보고["틈"] = self.보고.get("틈", 0) + len(z["틈"])

    # 표
    def 표(self, slide, it, 글꼴표):
        from lxml import etree
        a = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
        칸 = it["칸"]

        def 모서리(값들):
            out = []
            for v in sorted(값들):
                if not out or v - out[-1] > 1.5:
                    out.append(v)
            return out
        xs = 모서리([c["x"] for c in 칸] + [c["x"] + c["w"] for c in 칸])
        ys = 모서리([c["y"] for c in 칸] + [c["y"] + c["h"] for c in 칸])
        찾 = lambda 목록, v: min(range(len(목록)), key=lambda i: abs(목록[i] - v))  # noqa: E731
        nr, nc = len(ys) - 1, len(xs) - 1
        gf = slide.shapes.add_table(nr, nc, px_emu(xs[0]), px_emu(ys[0]), px_emu(xs[-1] - xs[0]), px_emu(ys[-1] - ys[0]))
        gf.name = f"표 {it['이름']}"
        tbl = gf.table
        tblPr = tbl._tbl.tblPr
        for k in ("firstRow", "bandRow", "firstCol", "lastRow", "lastCol", "bandCol"):
            tblPr.set(k, "0")
        sid = tblPr.find(f"{a}tableStyleId")
        if sid is None:
            sid = etree.SubElement(tblPr, f"{a}tableStyleId")
        sid.text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"   # 양식 없음 · 눈금 없음
        for i in range(nc):
            tbl.columns[i].width = px_emu(xs[i + 1] - xs[i])
        for i in range(nr):
            tbl.rows[i].height = px_emu(ys[i + 1] - ys[i])
        for c in 칸:
            r0, c0 = 찾(ys, c["y"]), 찾(xs, c["x"])
            r1, c1 = 찾(ys, c["y"] + c["h"]) - 1, 찾(xs, c["x"] + c["w"]) - 1
            cell = tbl.cell(r0, c0)
            if r1 > r0 or c1 > c0:
                cell.merge(tbl.cell(r1, c1))
            tc = cell._tc
            tcPr = tc.get_or_add_tcPr()
            for ch in list(tcPr):
                tcPr.remove(ch)
            pad = list(c["pad"])
            if c["줄"] and c["정렬"] == "l":
                첫 = c["줄"][0]["l"]
                나 = statistics.median([z["l"] for z in c["줄"][1:]]) if len(c["줄"]) > 1 else 첫
                pad[3] = max(0.0, min(첫, 나) - c["x"] - c["bw"][3])
            tcPr.set("marT", str(px_emu(pad[0]))); tcPr.set("marR", str(px_emu(pad[1])))
            tcPr.set("marB", str(px_emu(pad[2]))); tcPr.set("marL", str(px_emu(pad[3])))
            tcPr.set("anchor", {"middle": "ctr", "bottom": "b"}.get(c["va"], "t"))
            for i, 태그 in ((3, "lnL"), (1, "lnR"), (0, "lnT"), (2, "lnB")):
                색, 알 = css_색(c["bc"][i])
                if c["bw"][i] > 0 and 알 > 0 and c["bs"][i] not in ("none", "hidden"):
                    tcPr.append(_xml(f'<a:{태그} w="{px_emu(c["bw"][i])}"><a:solidFill>{_색_xml(색, 알 * c["op"])}</a:solidFill></a:{태그}>'))
                else:
                    tcPr.append(_xml(f"<a:{태그} w=\"0\"><a:noFill/></a:{태그}>"))
            bg색, bg알 = css_색(c["bg"])
            tcPr.append(_xml(_채움_xml(bg색 if bg알 > 0 else None, bg알, None, c["op"])))
            txBody = tc.find(f"{a}txBody")
            if c["줄"]:
                배치 = 글상자_배치(c["줄"], c["정렬"], c.get("lh"), 가운데=c["va"] == "middle")
                if c["정렬"] != "l":
                    배치["marL"] = 배치["indent"] = 0
                else:   # 칸 안 내어쓰기는 칸의 왼쪽 안쪽 여백 기준
                    안왼 = c["x"] + pad[3] + c["bw"][3]
                    배치["marL"], 배치["indent"] = max(0, 나 - 안왼), 첫 - 나
                self._문단(txBody, c["줄"], 글꼴표, c["정렬"], 배치)
        self.보고["표"] += 1

    # 그림
    def _그림_넣기(self, slide, 자료, x, y, w, h, 이름, 자르기=None, 둥=0, op=1.0, it=None):
        from pptx.enum.shapes import MSO_SHAPE
        pic = slide.shapes.add_picture(io.BytesIO(자료), px_emu(x), px_emu(y), px_emu(w), px_emu(h))
        if 자르기:
            pic.crop_left, pic.crop_top, pic.crop_right, pic.crop_bottom = (max(0.0, v) for v in 자르기)
        if 둥 > 0.5:
            pic.auto_shape_type = MSO_SHAPE.ROUNDED_RECTANGLE
            geom = pic._element.spPr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}prstGeom")
            av = geom.find("{http://schemas.openxmlformats.org/drawingml/2006/main}avLst")
            for c in list(av):
                av.remove(c)
            av.append(_xml(f'<a:gd name="adj" fmla="val {int(min(50000, 둥 / min(w, h) * 100000))}"/>'))
        if op < 0.999:
            blip = pic._element.blipFill.find("{http://schemas.openxmlformats.org/drawingml/2006/main}blip")
            blip.append(_xml(f'<a:alphaModFix amt="{int(op * 100000)}"/>'))
        pic.name = 이름
        if it is not None:
            self._회전(pic, it, x, y, w, h)
        return pic

    def _svg_붙이기(self, pic, svg_글: str):
        from pptx.opc.package import Part
        from pptx.opc.constants import RELATIONSHIP_TYPE as RT
        pkg = pic.part.package
        part = Part(pkg.next_partname("/ppt/media/image%d.svg"), "image/svg+xml", pkg, svg_글.encode("utf-8"))
        rid = pic.part.relate_to(part, RT.IMAGE)
        blip = pic._element.blipFill.find("{http://schemas.openxmlformats.org/drawingml/2006/main}blip")
        blip.append(_xml(
            '<a:extLst><a:ext uri="{96DAC541-7B7A-43D3-8B79-37D633B846F1}">'
            '<asvg:svgBlip xmlns:asvg="http://schemas.microsoft.com/office/drawing/2016/SVG/main" '
            f'r:embed="{rid}"/></a:ext></a:extLst>'))

    def 그림(self, slide, it):
        경로 = Path(unquote(urlparse(it["src"]).path))
        if 경로.name == "S07-비정형작업.svg":
            return self.도넛(slide, it)
        if 경로.suffix.lower() == ".svg":
            글 = 경로.read_text(encoding="utf-8")
            글 = re.sub(r"<\?xml[^>]*\?>|<!DOCTYPE[^>]*>", "", 글, flags=re.S).strip()
            글 = re.sub(r'(<svg\b[^>]*?)\swidth="[^"]*"', r"\1", 글, count=1)
            글 = re.sub(r'(<svg\b[^>]*?)\sheight="[^"]*"', r"\1", 글, count=1)
            글 = 글.replace("<svg", f'<svg width="{it["w"]}" height="{it["h"]}"', 1)
            it["이름"] = 경로.name
            self._svg_대기.append((slide, it, 글))
            self.보고["SVG"] += 1
            return
        자료 = 경로.read_bytes()
        x, y, w, h = it["x"], it["y"], it["w"], it["h"]
        bx, by, bw, bh = it["보임"]["x"], it["보임"]["y"], it["보임"]["w"], it["보임"]["h"]
        if bw < 0.5 or bh < 0.5:
            return
        if it["fit"] == "cover":
            px_ = [float(v[:-1]) / 100 if v.endswith("%") else 0.5 for v in it["pos"].split()[:2]]
            자 = cover_자르기(it["nw"], it["nh"], w, h, (bx - x, by - y, bw, bh), tuple(px_) if len(px_) == 2 else (0.5, 0.5))
        elif it["fit"] == "contain":
            s = min(w / it["nw"], h / it["nh"])
            dw, dh = it["nw"] * s, it["nh"] * s
            bx, by, bw, bh = x + (w - dw) / 2, y + (h - dh) / 2, dw, dh
            자 = None
        else:
            자 = ((bx - x) / w, (by - y) / h, (x + w - bx - bw) / w, (y + h - by - bh) / h)
        if it.get("filter") not in (None, "none"):
            self.보고["경고"].append(f"{self.장}: 그림 필터 {it['filter']} 는 넣지 않음 — {경로.name}")
        self._그림_넣기(slide, 자료, bx, by, bw, bh, f"그림 {경로.name}", 자, it.get("둥", 0), it["op"], it)
        self.보고["그림"] += 1

    def svg(self, slide, it):
        self._svg_대기.append((slide, it, it["svg"]))
        self.보고["SVG"] += 1

    def 캔버스(self, slide, it):
        if not it.get("data"):
            self.보고["경고"].append(f"{self.장}: 캔버스 {it['id']} 그림 못 얻음")
            return
        자료 = base64.b64decode(it["data"].split(",", 1)[1])
        if self._뒤흐림:
            자료 = 뒤흐림_적용(자료, it, self._뒤흐림)
        self._그림_넣기(slide, 자료, it["x"], it["y"], it["w"], it["h"], f"캔버스 {it['id']}", op=it["op"], it=it)
        self.보고["PNG"].append(f"{self.장} 캔버스 #{it['id']} — 인트로 물리 연출(움직임)을 한 장면으로 · 2배"
                               + (" · 유리 카드 뒤는 흐리게(backdrop-filter)" if self._뒤흐림 else ""))

    def 도넛(self, slide, it):
        """S07 미터 — 차트_도넛.py 와 같은 값(54%) · 색 · 고리 두께로 네이티브 도넛 차트."""
        from pptx.chart.data import CategoryChartData
        from pptx.enum.chart import XL_CHART_TYPE
        from pptx.dml.color import RGBColor
        값 = 54
        cd = CategoryChartData()
        cd.categories = ["비정형 작업", "그 밖"]
        cd.add_series("끼임 사망사고 비율", (값, 100 - 값))
        x, y, w, h = it["x"], it["y"], it["w"], it["h"]
        # 차트_도넛.py: 축 −1~1 · 바깥 반지름 0.98 · 두께 0.17
        m = w * 0.01
        gf = slide.shapes.add_chart(XL_CHART_TYPE.DOUGHNUT, px_emu(x + m), px_emu(y + m), px_emu(w - 2 * m), px_emu(h - 2 * m), cd)
        gf.name = "차트 비정형 작업 비율"
        ch = gf.chart
        ch.has_legend = False
        ch.has_title = False
        pl = ch.plots[0]
        pl.vary_by_categories = True
        for i, c in enumerate(("D63027", "FBE8D8")):
            pt = pl.series[0].points[i]
            pt.format.fill.solid()
            pt.format.fill.fore_color.rgb = RGBColor.from_string(c)
            pt.format.line.fill.background()
        cs = ch._chartSpace
        c_ns = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"
        dn = cs.find(f".//{c_ns}doughnutChart")
        for tag, val in (("firstSliceAng", "0"), ("holeSize", str(int(round((0.98 - 0.17) / 0.98 * 100)))) ):
            el = dn.find(f"{c_ns}{tag}")
            if el is None:
                from lxml import etree
                el = etree.SubElement(dn, f"{c_ns}{tag}")
            el.set("val", val)
        pa = cs.find(f"{c_ns}chart/{c_ns}plotArea")
        lay = pa.find(f"{c_ns}layout")
        if lay is not None:
            pa.remove(lay)
        pa.insert(0, _xml('<c:layout xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart"><c:manualLayout>'
                          '<c:layoutTarget val="inner"/><c:xMode val="edge"/><c:yMode val="edge"/>'
                          '<c:x val="0"/><c:y val="0"/><c:w val="1"/><c:h val="1"/></c:manualLayout></c:layout>'))
        # 차트 · 그림 영역 바탕 없음 · 둘레 없음
        for 영역 in (cs.find(f"{c_ns}chart/{c_ns}plotArea"), cs):
            spPr = 영역.find(f"{c_ns}spPr")
            if spPr is None:
                from lxml import etree
                spPr = etree.SubElement(영역, f"{c_ns}spPr")
                if 영역 is cs:   # c:spPr 는 txPr 앞 · externalData 앞 — 순서 맞추기
                    cs.remove(spPr)
                    idx = [i for i, e in enumerate(cs) if e.tag in (f"{c_ns}txPr", f"{c_ns}externalData", f"{c_ns}printSettings", f"{c_ns}userShapes")]
                    cs.insert(idx[0] if idx else len(cs), spPr)
            for c in list(spPr):
                spPr.remove(c)
            spPr.append(_xml("<a:noFill/>"))
            spPr.append(_xml("<a:ln><a:noFill/></a:ln>"))
        self.보고["차트"] += 1

    def svg_마무리(self):
        """기다리던 SVG 를 한 번에 PNG(2배)로 떠서 그림 + svgBlip(벡터)으로 넣는다 — 자리 순서는 장 안 순서를 지키려고 미리 잡아 둔 자리 도형과 바꾼다."""
        if not self._svg_대기:
            return
        pngs = svg_png([(글, it["w"], it["h"]) for _, it, 글 in self._svg_대기])
        for (slide, it, 글), png in zip(self._svg_대기, pngs):
            자리 = it["_자리"]
            pic = self._그림_넣기(slide, png, it["x"], it["y"], it["w"], it["h"], f"SVG {it['이름']}", op=it["op"], it=it)
            self._svg_붙이기(pic, 글)
            # 자리 도형 위치(z 순서)로 옮긴다
            sp_tree = slide.shapes._spTree
            sp_tree.remove(pic._element)
            자리.addprevious(pic._element)
            sp_tree.remove(자리)
            for _, 묶음 in self._애니:            # 애니 묶음에 잡힌 자리 도형 → 실제 그림
                for 목록 in 묶음.values():
                    목록[:] = [pic._element if e is 자리 else e for e in 목록]

    # 장
    def 장_만들기(self, 장):
        from pptx.dml.color import RGBColor
        self.장 = 장["id"]
        slide = self.prs.slides.add_slide(self.빈판)
        색, 알 = css_색(장["bg"])
        if 알 > 0:
            slide.background.fill.solid()
            slide.background.fill.fore_color.rgb = RGBColor.from_string(색)
        글꼴표 = 장["글꼴"]
        self._뒤흐림 = 장.get("뒤흐림", [])
        self._바탕 = 색 if 알 > 0 else None
        self._상자들 = [it for it in 장["items"] if it["kind"] == "box"]
        for w in 장.get("경고", []):
            self.보고["경고"].append(f"{장['id']}: {w}")
        묶음: dict[str, list] = {}
        self._애니.append((slide, 묶음))
        for it in sorted(장["items"], key=lambda i: (i["z"], i["순"])):
            전 = set(slide.shapes._spTree)      # 요소를 쥐고 있어야 같은 lxml 객체가 돌아온다 — id() 는 객체가 버려지면 재사용돼 앞 도형까지 「새것」이 됐다
            self._장_항목(slide, it, 글꼴표)
            if it.get("anim"):
                새것 = [e for e in slide.shapes._spTree if e not in 전]
                묶음.setdefault(it["anim"], []).extend(새것)
        return slide

    def _장_항목(self, slide, it, 글꼴표):
        if True:
            k = it["kind"]
            if k == "box":
                self.도형(slide, it)
            elif k == "text":
                self.글상자(slide, it, 글꼴표)
            elif k == "table":
                self.표(slide, it, 글꼴표)
            elif k == "img":
                if Path(unquote(urlparse(it["src"]).path)).suffix.lower() == ".svg" and \
                        Path(unquote(urlparse(it["src"]).path)).name != "S07-비정형작업.svg":
                    self._자리(slide, it)
                self.그림(slide, it)
            elif k == "svg":
                self._자리(slide, it)
                self.svg(slide, it)
            elif k == "canvas":
                self.캔버스(slide, it)

    def _자리(self, slide, it):
        """SVG 는 나중에 한꺼번에 PNG 로 뜬다 — 쌓는 순서를 지키려고 빈 자리 표시를 먼저 놓는다."""
        from lxml import etree
        el = etree.SubElement(slide.shapes._spTree, "{http://schemas.openxmlformats.org/presentationml/2006/main}sp")
        it["_자리"] = el

    def 구역(self, 장들):
        """PowerPoint 구역 — 간지(Ⅰ~Ⅴ) · 부록 앞에서 나눈다."""
        from lxml import etree
        이름들 = 구역_이름들(장들)
        p14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"
        pres = self.prs.part._element
        ids = [s.get("id") for s in pres.find("{http://schemas.openxmlformats.org/presentationml/2006/main}sldIdLst")]
        lst = etree.Element(f"{{{p14}}}sectionLst", nsmap={"p14": p14})
        for 이름 in dict.fromkeys(이름들):
            sec = etree.SubElement(lst, f"{{{p14}}}section", name=이름, id="{" + str(uuid.uuid4()).upper() + "}")
            sl = etree.SubElement(sec, f"{{{p14}}}sldIdLst")
            for sid, n in zip(ids, 이름들):
                if n == 이름:
                    etree.SubElement(sl, f"{{{p14}}}sldId", id=sid)
        ext_lst = pres.find("{http://schemas.openxmlformats.org/presentationml/2006/main}extLst")
        if ext_lst is None:
            ext_lst = etree.SubElement(pres, "{http://schemas.openxmlformats.org/presentationml/2006/main}extLst")
        ext = etree.SubElement(ext_lst, "{http://schemas.openxmlformats.org/presentationml/2006/main}ext",
                               uri="{521415D9-36F7-43E2-AB2F-B90AF26B5E84}")
        ext.append(lst)
        return 이름들

    def 애니_마무리(self):
        """data-anim 묶음(번호 순) → 차례대로 나타나기 · --전환 이면 모든 장에 페이드 장 넘김."""
        for slide, 묶음 in self._애니:
            순서 = []
            for k in sorted(묶음, key=lambda v: float(v)):
                ids = []
                for e in 묶음[k]:
                    nv = e.find(".//{http://schemas.openxmlformats.org/presentationml/2006/main}cNvPr")
                    if nv is not None and nv.get("id") and int(nv.get("id")) not in ids:
                        ids.append(int(nv.get("id")))
                순서.append(ids)
            if 순서 or self.전환:
                애니_넣기(slide, 순서, self.전환)
                self.보고["애니 장"] += 1 if any(순서) else 0

    def 저장(self, 출력: Path):
        self.svg_마무리()
        self.애니_마무리()
        cp = self.prs.core_properties
        cp.title = "작업자 휴먼 에러 사전 예방 안전 시스템 — 융합프로젝트 최종 발표"
        cp.author = "4조"
        self.prs.save(출력)


# ── 대조(관문 G1 글 · G2 그림) ─────────────────────────────

보이는_글_JS = r"""
() => {
  const slide = document.querySelector('.slide.active');
  const 숨김 = el => { for (let e = el; e && e !== slide.parentElement; e = e.parentElement) {
      const cs = getComputedStyle(e);
      if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) < 0.01) return true;
      if (cs.backfaceVisibility === 'hidden' && /^matrix3d\(-1,/.test(cs.transform)) return true; }
    return false; };
  const 글 = [];
  const w = document.createTreeWalker(slide, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) { const t = w.currentNode.textContent.replace(/\s+/g, ' ').trim(); if (t && !숨김(w.currentNode.parentElement)) 글.push(t); }
  const 그림 = [...slide.querySelectorAll('img')].filter(i => !숨김(i)).map(i => decodeURIComponent(i.src).split('/').pop());
  return {id: slide.dataset.id, 글, 그림};
}
"""


def _납작(t: str) -> str:
    return re.sub(r"\s+", "", (t or "").replace("\u00a0", " ")).upper()


def 대조(html: Path, pptx: Path) -> dict:
    """G1 = 보이는 글 조각마다 같은 장 PPTX 글에 있나 · 순서 · G2 = <img> 마다 같은 이름 그림(또는 차트)이 있나."""
    from playwright.sync_api import sync_playwright
    from pptx import Presentation
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        pg.route(re.compile(r"^(https?|wss?|ftp):"), lambda route: route.abort())
        pg.goto(html.resolve().as_uri() + "?static=1")
        pg.wait_for_function("window.deck !== undefined")
        장들 = []
        for i in range(pg.evaluate("deck.count()")):
            pg.evaluate(f"deck.go({i})")
            장들.append(pg.evaluate(보이는_글_JS))
        b.close()
    prs = Presentation(pptx)
    빠진글, 순서, 빠진그림, 세부 = [], [], [], []
    for 장, sl in zip(장들, prs.slides):
        조각들 = []
        그림이름 = []
        for sh in sl.shapes:
            if sh.has_text_frame:
                조각들.append(sh.text_frame.text)
            if sh.has_table:
                조각들 += [c.text_frame.text for r in sh.table.rows for c in r.cells]
            if sh.shape_type == 13:   # 그림
                그림이름.append(sh.name)
            if sh.has_chart:
                그림이름.append("차트 S07-비정형작업.svg")
        전체 = _납작("".join(조각들))
        자리 = 0
        for t in 장["글"]:
            k = _납작(t)
            j = 전체.find(k, 자리)
            if j < 0:
                if k in 전체:
                    순서.append(f"{장['id']}: 「{t[:30]}」")
                else:
                    빠진글.append(f"{장['id']}: 「{t[:40]}」")
                continue
            자리 = j + len(k)
        for f in 장["그림"]:
            if not any(f in n for n in 그림이름):
                빠진그림.append(f"{장['id']}: {f}")
        세부.append({"장": 장["id"], "글조각": len(장["글"]), "img": len(장["그림"]), "PPTX 그림": len(그림이름)})
    return {"G1 빠진 글": 빠진글, "G1 순서 다름": 순서, "G2 빠진 그림": 빠진그림,
            "글조각": sum(d["글조각"] for d in 세부), "img": sum(d["img"] for d in 세부), "장": 세부}


def 만들기_실행(html: Path, 출력: Path, 측정_파일: Path | None = None, 전환: bool = False) -> dict:
    장들 = 측정(html)
    if 측정_파일:
        측정_파일.write_text(json.dumps(장들, ensure_ascii=False), encoding="utf-8")
    m = 만들기(html.parent)
    m.전환 = 전환
    for 장 in 장들:
        m.장_만들기(장)
    m.보고["구역"] = list(dict.fromkeys(m.구역(장들)))
    m.저장(출력)
    m.보고["장"] = len(장들)
    return m.보고


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="결과 중심 HTML 덱 → 편집할 수 있는 PPTX")
    ap.add_argument("html")
    ap.add_argument("출력")
    ap.add_argument("--측정", help="측정 결과(JSON)를 남길 곳")
    ap.add_argument("--대조만", action="store_true", help="만들지 않고 이미 있는 PPTX 를 HTML 과 대조(G1 글 · G2 그림)")
    ap.add_argument("--전환", action="store_true", help="모든 장에 페이드 장 넘김(본선판 · 설계서 §20)")
    a = ap.parse_args(argv)
    if not a.대조만:
        보고 = 만들기_실행(Path(a.html), Path(a.출력), Path(a.측정) if a.측정 else None, a.전환)
        print(json.dumps(보고, ensure_ascii=False, indent=1))
    d = 대조(Path(a.html), Path(a.출력))
    print(json.dumps({k: v for k, v in d.items() if k != "장"}, ensure_ascii=False, indent=1))
    return 0 if not (d["G1 빠진 글"] or d["G2 빠진 그림"]) else 1


if __name__ == "__main__":
    sys.exit(main())
