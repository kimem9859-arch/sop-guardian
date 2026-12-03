/* 동작.js — 5월 연습 중간발표 HTML 의 넘기기·진행 막대·도움말·전체 화면·사진 확대를 옮기고,
   16:9 무대 맞춤 · 쪽 번호 자동 · deck API · 정적 모드(?static=1, 검사·캡처용)를 더했다.
   사진은 파워포인트 애니메이션처럼 넘기기 키로 한 단계씩 확대·복구된다(관문 ① 사용자 요청). */
(function () {
  'use strict';
  const STATIC = new URLSearchParams(location.search).has('static');
  if (STATIC) document.documentElement.classList.add('static');

  // 16:9 무대 — 1920×1080 을 창에 맞게 통째로 확대·축소
  const stage = document.querySelector('.stage');
  function fit() {
    const s = Math.min(window.innerWidth / 1920, window.innerHeight / 1080);
    stage.style.transform = 'translate(-50%, -50%) scale(' + s + ')';
  }
  window.addEventListener('resize', fit);
  fit();

  const slides = Array.from(document.querySelectorAll('.slide'));
  const total = slides.length;
  const progress = document.getElementById('progress');
  const navHint = document.getElementById('navHint');

  // 쪽 번호 — data-nonum(인트로 등)을 뺀 순번 / 그 수 · 5월 모양(현재 번호만 굵게)
  const numbered = slides.filter(s => !s.hasAttribute('data-nonum'));
  const pad = n => String(n).padStart(2, '0');
  numbered.forEach((s, k) => {
    const pn = s.querySelector('.page-num');
    if (pn) pn.innerHTML = '<strong>' + pad(k + 1) + '</strong> / ' + pad(numbered.length);
  });

  // 사진 확대 — 5월 22번 슬라이드 라이트박스(.impl-photo-card → .photo-card)
  let backdrop = null, zoomed = null, parent = null, nextSib = null;
  if (document.querySelector('.photo-card[data-zoom]')) {          // 확대할 사진이 있을 때만 배경막
    backdrop = document.createElement('div');
    backdrop.className = 'photo-zoom-backdrop';
    document.body.appendChild(backdrop);
  }
  function closeZoom() {
    if (!zoomed) return;
    zoomed.classList.remove('zoomed');
    backdrop.classList.remove('active');
    if (parent) parent.insertBefore(zoomed, nextSib);
    zoomed = parent = nextSib = null;
  }
  function openZoom(card) {
    if (zoomed && zoomed !== card) closeZoom();
    if (zoomed === card) return;
    parent = card.parentNode; nextSib = card.nextSibling;
    document.body.appendChild(card);         // 무대의 확대·축소 영향을 받지 않게 body 로
    card.classList.add('zoomed');
    backdrop.classList.add('active');
    zoomed = card;
  }

  // 단계 — 넘기기 키가 먼저 장 안의 단계를 진행한다 · data-zoom 사진 카드마다 [확대, 복구](설계서 §9 ④ — 큰 사진은 확대 없음)
  let steps = [], k = 0;
  function stepsOf(slide) {
    const out = [];
    slide.querySelectorAll('.photo-card[data-zoom]').forEach(c => {
      out.push({ card: c, zoom: true });
      out.push({ card: c, zoom: false });
    });
    return out;
  }
  function apply(step, forward) {
    if (forward ? step.zoom : !step.zoom) openZoom(step.card); else closeZoom();
  }
  function stepIndex(card, zoom) {
    return steps.findIndex(s => s.card === card && s.zoom === zoom);
  }

  let current = Math.max(0, slides.findIndex(s => s.classList.contains('active')));
  function show(idx, atEnd) {
    idx = Math.min(Math.max(idx, 0), total - 1);
    closeZoom();
    slides[current].classList.remove('active');
    current = idx;
    void slides[current].offsetWidth;          // 애니메이션 재실행
    slides[current].classList.add('active');
    steps = stepsOf(slides[current]);
    k = atEnd ? steps.length : 0;              // 뒤로 들어오면 모든 단계를 마친 상태에서 시작
    if (progress) progress.style.width = ((current + 1) / total * 100) + '%';
    media();
    countUp();
  }
  // 숫자 올라감(2026-10-14 사용자 · 15 · 24쪽) — 장에 들어오면 [data-count] 의 첫 숫자를 0 에서 원래 값까지 한 번 올린다
  // 자릿수 · 단위(% · 초)는 원래 글 그대로 · 정적 모드 · 모션 줄임은 건드리지 않는다 · 장을 떠나면 원래 값으로 돌려 둔다
  const REDUCED = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let countToken = 0;
  function countUp() {
    const token = ++countToken;
    document.querySelectorAll('[data-count]').forEach(el => {
      const node = el.firstChild;
      if (!node || node.nodeType !== 3) return;
      if (el.dataset.countText == null) el.dataset.countText = node.nodeValue;
      node.nodeValue = el.dataset.countText;
    });
    if (STATIC || REDUCED) return;
    const els = [...slides[current].querySelectorAll('[data-count]')].filter(el => el.firstChild && el.firstChild.nodeType === 3);
    if (!els.length) return;
    const items = els.map(el => {
      const text = el.dataset.countText;
      const m = text.match(/\d+(?:\.\d+)?/);
      return m ? { node: el.firstChild, text, m, to: parseFloat(m[0]), dec: (m[0].split('.')[1] || '').length } : null;
    }).filter(Boolean);
    const put = (it, v) => { it.node.nodeValue = it.text.slice(0, it.m.index) + v.toFixed(it.dec) + it.text.slice(it.m.index + it.m[0].length); };
    items.forEach(it => put(it, 0));
    setTimeout(() => {
      if (token !== countToken) return;
      const t0 = performance.now(), dur = 1000;
      (function tick(now) {
        if (token !== countToken) return;
        const p = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - p, 3);
        items.forEach(it => put(it, it.to * e));
        if (p < 1) requestAnimationFrame(tick); else items.forEach(it => { it.node.nodeValue = it.text; });
      })(t0);
    }, 1500);
  }
  // 영상 크게 보기 — 화면 전체(16:9 · 남는 곳은 검게) · 재생 중에 누르거나 Esc 로 제자리 · 장을 넘기면 제자리(사용자 2026-10-13)
  // 사진 확대처럼 body 로 옮긴다(무대의 확대 · 축소를 받지 않게) — 옮겨도 재생은 이어진다
  let vidFull = null, vidHome = null, vidNext = null;
  function vidRestore() {
    if (!vidFull) return;
    vidFull.classList.remove('full');
    if (vidHome) vidHome.insertBefore(vidFull, vidNext);
    vidFull = vidHome = vidNext = null;
  }
  function vidExpand(box) {
    if (vidFull === box) return;
    vidRestore();
    vidHome = box.parentNode; vidNext = box.nextSibling;
    document.body.appendChild(box);
    box.classList.add('full');
    vidFull = box;
  }
  // 기능 영상 — 그 장에 들어오면 첫 장면에서 멈춰 기다림 · 누르면 화면 전체로 커진 채 멈춤 · 거기서 재생 버튼을 눌러 소리와 함께 시작(사용자 2026-10-13)
  // 장을 떠나면 멈추고 제자리 · 정적 모드(검사 · 캡처)는 첫 화면 + 재생 버튼
  function media() {
    vidRestore();
    document.querySelectorAll('video[data-video]').forEach(v => {
      v.pause();
      if (v.closest('.slide') === slides[current] && !STATIC) v.currentTime = 0;
    });
  }
  document.querySelectorAll('video[data-video]').forEach(v => {
    const box = v.closest('.k-vid');
    const btn = box.querySelector('.k-vid-play');
    const start = () => v.play().catch(() => {});
    v.addEventListener('play', () => box.classList.add('playing'));
    v.addEventListener('pause', () => box.classList.remove('playing'));
    // 누르기(사용자 2026-10-13 「누르면 바로 재생되는데 확대된 상태(정지상태)에서 재생」)
    // 작게 있을 때 = 화면 전체로 크게(멈춘 채) · 크게 · 멈춤 = 재생 · 크게 · 재생 중 = 제자리(재생은 이어짐)
    const tap = (e) => {
      e.stopPropagation();                     // 화면 가장자리 클릭으로 장이 넘어가지 않게
      if (vidFull !== box) { vidExpand(box); return; }
      if (v.paused) { start(); return; }
      vidRestore();
    };
    if (btn) btn.addEventListener('click', (e) => { btn.blur(); tap(e); });
    v.addEventListener('click', tap);
    v.addEventListener('ended', () => {        // 영상이 끝나면 제자리로 돌리고 다음 장으로(사용자 2026-10-13)
      if (STATIC) return;
      vidRestore();
      if (box.closest('.slide') === slides[current]) next();
    });
  });
  function next() {
    if (k < steps.length) { apply(steps[k], true); k++; }
    else if (current < total - 1) show(current + 1, false);
  }
  function prev() {
    if (k > 0) { k--; apply(steps[k], false); }
    else if (current > 0) show(current - 1, true);
  }
  function escClose() {                        // Esc·배경 클릭 — 닫고, 기다리던 「복구」 단계는 건너뛴다
    if (!zoomed) return;
    const c = zoomed;
    closeZoom();
    const j = stepIndex(c, false);
    if (j >= k) k = j + 1;
  }

  function toggleFullscreen() {
    if (!document.fullscreenElement) document.documentElement.requestFullscreen().catch(() => {});
    else document.exitFullscreen().catch(() => {});
  }
  function hint(ms) {
    if (!navHint) return;
    navHint.classList.add('show');
    setTimeout(() => navHint.classList.remove('show'), ms);
  }

  document.addEventListener('keydown', (e) => {
    switch (e.key) {
      case ' ': case 'ArrowRight': case 'ArrowDown': case 'PageDown': case 'Enter': case 'n': case 'N':
        e.preventDefault(); next(); break;
      case 'ArrowLeft': case 'ArrowUp': case 'PageUp': case 'Backspace': case 'p': case 'P':
        e.preventDefault(); prev(); break;
      case 'Home': e.preventDefault(); show(0, false); break;
      case 'End': e.preventDefault(); show(total - 1, false); break;
      case 'Escape': escClose(); vidRestore(); break;
      case 'f': case 'F': e.preventDefault(); toggleFullscreen(); break;
      case '?': case 'h': case 'H': hint(3000); break;
    }
  });
  document.addEventListener('click', (e) => {
    if (e.target.closest('a, button')) return;
    const x = e.clientX, w = window.innerWidth;
    if (x > w * 0.7) next(); else if (x < w * 0.3) prev();
  });

  // 사진을 직접 클릭해도 확대·복구 — 단계 위치를 맞춰 다음 키가 다음 사진으로 이어지게
  document.querySelectorAll('.photo-card[data-zoom]').forEach(card => card.addEventListener('click', (e) => {
    e.stopPropagation();
    if (card.classList.contains('zoomed')) {
      closeZoom();
      const j = stepIndex(card, false);
      if (j >= 0) k = j + 1;
    } else {
      openZoom(card);
      const j = stepIndex(card, true);
      if (j >= 0) k = j + 1;
    }
  }));
  if (backdrop) backdrop.addEventListener('click', (e) => { e.stopPropagation(); escClose(); });

  window.deck = { count: () => total, index: () => current, go: i => show(i, false) };
  slides[current].classList.add('active');
  steps = stepsOf(slides[current]);
  if (progress) progress.style.width = ((current + 1) / total * 100) + '%';
  media();
  if (!STATIC) hint(4000);
})();
