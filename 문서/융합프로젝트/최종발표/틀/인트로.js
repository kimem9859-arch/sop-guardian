/* 인트로.js — 5월 연습 중간발표 HTML 의 인트로 물리 시뮬레이션(정적 모드 가드만 추가) */

  // ==================== 인트로 물리 시뮬레이션 ====================
  (function() {
    if (new URLSearchParams(location.search).has('static')) return;  // 검사·캡처 때는 돌리지 않는다
    const canvas = document.getElementById('introCanvas');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');

    // 메트릭 DOM
    const M = {
      particles: document.getElementById('metricParticles'),
      collisions: document.getElementById('metricCollisions'),
      fps: document.getElementById('metricFps'),
      elapsed: document.getElementById('metricElapsed'),
      frame: document.getElementById('metricFrame'),
      dt: document.getElementById('metricDt'),
      vAvg: document.getElementById('metricVAvg'),
      vMax: document.getElementById('metricVMax'),
      energy: document.getElementById('metricEnergy'),
    };

    let W = canvas.clientWidth;
    let H = canvas.clientHeight;
    const DPR = window.devicePixelRatio || 1;

    function resize() {
      W = canvas.clientWidth;
      H = canvas.clientHeight;
      canvas.width = W * DPR;
      canvas.height = H * DPR;
      ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    }
    resize();
    window.addEventListener('resize', resize);

    // 색상 팔레트 (홀로그래픽 + 워밍한 톤)
    const PALETTE = [
      { c1: '#E85D2F', c2: '#F4A261' },  // 오렌지
      { c1: '#D63027', c2: '#E85D2F' },  // 레드 → 오렌지
      { c1: '#F59E42', c2: '#FBBF24' },  // 살구 → 노랑
      { c1: '#EC4899', c2: '#F472B6' },  // 핑크
      { c1: '#8B5CF6', c2: '#A78BFA' },  // 보라
      { c1: '#3B82F6', c2: '#60A5FA' },  // 블루
      { c1: '#10B981', c2: '#34D399' },  // 민트
      { c1: '#F87171', c2: '#FCA5A5' },  // 살몬
    ];

    // 입자 클래스
    class Particle {
      constructor(x, y, r) {
        this.x = x; this.y = y; this.r = r;
        const speed = 25 + Math.random() * 35;  // px/s (차분: 25~60)
        const ang = Math.random() * Math.PI * 2;
        this.vx = Math.cos(ang) * speed;
        this.vy = Math.sin(ang) * speed;
        this.rot = 0;
        this.vrot = (Math.random() - 0.5) * 0.6;
        this.mass = r * r;
        this.palette = PALETTE[Math.floor(Math.random() * PALETTE.length)];
        this.trail = [];
        this.maxTrail = 6;
        this.squash = 0;
        this.squashDir = 0;
        this.shape = Math.random() < 0.5 ? 'circle' : 'rounded';
        this.alpha = 0.4 + Math.random() * 0.2;  // 본체 투명도 0.4~0.6
      }

      update(dt) {
        // 위치 갱신
        this.x += this.vx * dt;
        this.y += this.vy * dt;
        this.rot += this.vrot * dt;

        // 스쿼시 회복
        if (this.squash > 0) this.squash *= 0.85;

        // 잔상 기록 (속도 비례 자주)
        const v = Math.hypot(this.vx, this.vy);
        if (v > 50) {
          this.trail.push({ x: this.x, y: this.y, age: 0 });
          if (this.trail.length > this.maxTrail) this.trail.shift();
        }
        this.trail.forEach(t => t.age += dt);
        this.trail = this.trail.filter(t => t.age < 0.5);

        // 벽 충돌
        let collided = false;
        if (this.x - this.r < 0) {
          this.x = this.r;
          this.vx = Math.abs(this.vx);
          collided = true;
          this.squash = 1; this.squashDir = 0;
          spawnBurst(this.x, this.y, this.palette.c1, 4);
          rings.push({ x: this.x, y: this.y, r: this.r, age: 0, color: this.palette.c1 });
          changeColor(this);
        }
        if (this.x + this.r > W) {
          this.x = W - this.r;
          this.vx = -Math.abs(this.vx);
          collided = true;
          this.squash = 1; this.squashDir = 0;
          spawnBurst(this.x, this.y, this.palette.c1, 4);
          rings.push({ x: this.x, y: this.y, r: this.r, age: 0, color: this.palette.c1 });
          changeColor(this);
        }
        if (this.y - this.r < 0) {
          this.y = this.r;
          this.vy = Math.abs(this.vy);
          collided = true;
          this.squash = 1; this.squashDir = Math.PI / 2;
          spawnBurst(this.x, this.y, this.palette.c1, 4);
          rings.push({ x: this.x, y: this.y, r: this.r, age: 0, color: this.palette.c1 });
          changeColor(this);
        }
        if (this.y + this.r > H) {
          this.y = H - this.r;
          this.vy = -Math.abs(this.vy);
          collided = true;
          this.squash = 1; this.squashDir = Math.PI / 2;
          spawnBurst(this.x, this.y, this.palette.c1, 4);
          rings.push({ x: this.x, y: this.y, r: this.r, age: 0, color: this.palette.c1 });
          changeColor(this);
        }
        if (collided) stats.collisions++;
      }

      draw(ctx) {
        // 트레일
        for (let i = 0; i < this.trail.length; i++) {
          const t = this.trail[i];
          const alpha = (1 - t.age / 0.5) * 0.15 * (i / this.trail.length);
          ctx.beginPath();
          ctx.fillStyle = this.palette.c1 + Math.floor(alpha * 255).toString(16).padStart(2, '0');
          ctx.arc(t.x, t.y, this.r * 0.7, 0, Math.PI * 2);
          ctx.fill();
        }

        // 글로우
        const v = Math.hypot(this.vx, this.vy);
        const glowR = this.r + 8 + v * 0.05;
        const grad = ctx.createRadialGradient(this.x, this.y, this.r * 0.5, this.x, this.y, glowR);
        grad.addColorStop(0, this.palette.c1 + '50');
        grad.addColorStop(1, this.palette.c1 + '00');
        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.arc(this.x, this.y, glowR, 0, Math.PI * 2);
        ctx.fill();

        // 본체 (스쿼시 적용)
        ctx.save();
        ctx.globalAlpha = this.alpha;
        ctx.translate(this.x, this.y);
        ctx.rotate(this.rot);
        const sx = 1 + this.squash * 0.3 * Math.cos(this.squashDir);
        const sy = 1 + this.squash * 0.3 * Math.sin(this.squashDir);
        ctx.scale(sx, sy);

        // 그라데이션 채우기 (홀로그래픽)
        const bodyGrad = ctx.createLinearGradient(-this.r, -this.r, this.r, this.r);
        bodyGrad.addColorStop(0, this.palette.c1);
        bodyGrad.addColorStop(1, this.palette.c2);
        ctx.fillStyle = bodyGrad;

        if (this.shape === 'circle') {
          ctx.beginPath();
          ctx.arc(0, 0, this.r, 0, Math.PI * 2);
          ctx.fill();
        } else {
          // 둥근 사각형
          const r = this.r * 0.4;
          const s = this.r;
          ctx.beginPath();
          ctx.moveTo(-s + r, -s);
          ctx.lineTo(s - r, -s);
          ctx.quadraticCurveTo(s, -s, s, -s + r);
          ctx.lineTo(s, s - r);
          ctx.quadraticCurveTo(s, s, s - r, s);
          ctx.lineTo(-s + r, s);
          ctx.quadraticCurveTo(-s, s, -s, s - r);
          ctx.lineTo(-s, -s + r);
          ctx.quadraticCurveTo(-s, -s, -s + r, -s);
          ctx.closePath();
          ctx.fill();
        }

        // 광택 (하이라이트)
        const hlGrad = ctx.createRadialGradient(-this.r * 0.3, -this.r * 0.3, 0, -this.r * 0.3, -this.r * 0.3, this.r);
        hlGrad.addColorStop(0, 'rgba(255,255,255,0.6)');
        hlGrad.addColorStop(1, 'rgba(255,255,255,0)');
        ctx.fillStyle = hlGrad;
        ctx.beginPath();
        if (this.shape === 'circle') {
          ctx.arc(0, 0, this.r, 0, Math.PI * 2);
        } else {
          ctx.rect(-this.r, -this.r, this.r * 2, this.r * 2);
        }
        ctx.fill();

        ctx.restore();
      }
    }

    function changeColor(p) {
      let n;
      do {
        n = PALETTE[Math.floor(Math.random() * PALETTE.length)];
      } while (n === p.palette);
      p.palette = n;
    }

    // 도형끼리 충돌 처리
    function resolveParticleCollision(a, b) {
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const dist = Math.hypot(dx, dy);
      const minDist = a.r + b.r;
      if (dist >= minDist || dist === 0) return;

      // 위치 분리
      const overlap = (minDist - dist) / 2;
      const nx = dx / dist;
      const ny = dy / dist;
      a.x -= nx * overlap;
      a.y -= ny * overlap;
      b.x += nx * overlap;
      b.y += ny * overlap;

      // 운동량 교환 (탄성 충돌)
      const rvx = b.vx - a.vx;
      const rvy = b.vy - a.vy;
      const velAlongNormal = rvx * nx + rvy * ny;
      if (velAlongNormal > 0) return;
      const e = 0.92; // 탄성 계수
      const j = -(1 + e) * velAlongNormal / (1/a.mass + 1/b.mass);
      const impulseX = j * nx;
      const impulseY = j * ny;
      a.vx -= impulseX / a.mass;
      a.vy -= impulseY / a.mass;
      b.vx += impulseX / b.mass;
      b.vy += impulseY / b.mass;

      // 각운동 변화
      a.vrot += (Math.random() - 0.5) * 2;
      b.vrot += (Math.random() - 0.5) * 2;

      // 스쿼시
      a.squash = 0.7; a.squashDir = Math.atan2(ny, nx);
      b.squash = 0.7; b.squashDir = Math.atan2(-ny, -nx);

      stats.collisions++;

      // 작은 파동
      const midX = (a.x + b.x) / 2;
      const midY = (a.y + b.y) / 2;
      rings.push({ x: midX, y: midY, r: Math.min(a.r, b.r), age: 0, color: a.palette.c1 });
      spawnBurst(midX, midY, a.palette.c1, 3);
    }

    // 파티클 폭발
    const bursts = [];
    function spawnBurst(x, y, color, n) {
      for (let i = 0; i < n; i++) {
        const ang = Math.random() * Math.PI * 2;
        const speed = 100 + Math.random() * 200;
        bursts.push({
          x, y,
          vx: Math.cos(ang) * speed,
          vy: Math.sin(ang) * speed,
          r: 1 + Math.random() * 2,
          color,
          age: 0,
          life: 0.5 + Math.random() * 0.3,
        });
      }
    }

    // 링 파동
    const rings = [];

    // 입자 생성
    const particles = [];
    const baseSize = Math.min(W, H) * 0.055;
    const N = 8;
    for (let i = 0; i < N; i++) {
      const r = baseSize * (0.8 + Math.random() * 0.8);
      const x = r + Math.random() * (W - r * 2);
      const y = r + Math.random() * (H - r * 2);
      particles.push(new Particle(x, y, r));
    }

    // 통계
    const stats = {
      collisions: 0,
      startTime: performance.now(),
      frame: 0,
      vMax: 0,
    };

    // 메인 루프
    let lastT = performance.now();
    let fpsHistory = [];
    const introSlide = canvas.closest('.slide');
    function loop(now) {
      const dt = Math.min((now - lastT) / 1000, 0.05);  // 50ms 캡
      lastT = now;
      // 인트로를 넘긴 동안은 계산 · 그리기를 쉰다(2026-10-14) — 돌아오면 이어서 돈다
      if (introSlide && !introSlide.classList.contains('active')) { requestAnimationFrame(loop); return; }
      stats.frame++;

      // FPS 계산
      const fps = 1 / dt;
      fpsHistory.push(fps);
      if (fpsHistory.length > 30) fpsHistory.shift();

      // 클리어
      ctx.clearRect(0, 0, W, H);

      // 링 파동 그리기 (배경)
      for (let i = rings.length - 1; i >= 0; i--) {
        const ring = rings[i];
        ring.age += dt;
        if (ring.age > 0.6) {
          rings.splice(i, 1);
          continue;
        }
        const t = ring.age / 0.6;
        const r = ring.r + t * 80;
        ctx.beginPath();
        ctx.strokeStyle = ring.color + Math.floor((1 - t) * 200).toString(16).padStart(2, '0');
        ctx.lineWidth = 2 * (1 - t);
        ctx.arc(ring.x, ring.y, r, 0, Math.PI * 2);
        ctx.stroke();
      }

      // 도형끼리 충돌 검사 + 처리
      for (let i = 0; i < particles.length; i++) {
        for (let j = i + 1; j < particles.length; j++) {
          resolveParticleCollision(particles[i], particles[j]);
        }
      }

      // 입자 업데이트 + 그리기
      let vSum = 0;
      let vMaxNow = 0;
      let energy = 0;
      for (const p of particles) {
        p.update(dt);
        p.draw(ctx);
        const v = Math.hypot(p.vx, p.vy);
        vSum += v;
        if (v > vMaxNow) vMaxNow = v;
        energy += 0.5 * p.mass * v * v;
      }
      stats.vMax = Math.max(stats.vMax, vMaxNow);

      // 파티클 폭발 그리기
      for (let i = bursts.length - 1; i >= 0; i--) {
        const b = bursts[i];
        b.age += dt;
        if (b.age > b.life) {
          bursts.splice(i, 1);
          continue;
        }
        b.x += b.vx * dt;
        b.y += b.vy * dt;
        b.vx *= 0.96;
        b.vy *= 0.96;
        const t = b.age / b.life;
        ctx.beginPath();
        ctx.fillStyle = b.color + Math.floor((1 - t) * 255).toString(16).padStart(2, '0');
        ctx.arc(b.x, b.y, b.r * (1 - t * 0.5), 0, Math.PI * 2);
        ctx.fill();
      }

      // 메트릭 갱신 (10프레임마다)
      if (stats.frame % 6 === 0) {
        const avgFps = fpsHistory.reduce((a, b) => a + b, 0) / fpsHistory.length;
        const elapsedMs = now - stats.startTime;
        const min = Math.floor(elapsedMs / 60000);
        const sec = (elapsedMs % 60000) / 1000;
        if (M.particles) M.particles.textContent = particles.length;
        if (M.collisions) M.collisions.textContent = stats.collisions;
        if (M.fps) M.fps.textContent = avgFps.toFixed(0);
        if (M.elapsed) M.elapsed.textContent = `${String(min).padStart(2,'0')}:${sec.toFixed(2).padStart(5,'0')}`;
        if (M.frame) M.frame.textContent = stats.frame;
        if (M.dt) M.dt.textContent = (dt * 1000).toFixed(2) + 'ms';
        if (M.vAvg) M.vAvg.textContent = (vSum / particles.length).toFixed(0) + ' px/s';
        if (M.vMax) M.vMax.textContent = stats.vMax.toFixed(0) + ' px/s';
        if (M.energy) M.energy.textContent = (energy / 1000).toFixed(1) + ' J';
      }

      requestAnimationFrame(loop);
    }
    requestAnimationFrame(loop);
  })();


  // ==================== 앞면 문구 바꾸기(2026-10-14 사용자) ====================
  // 18초 왕복(introFlip)마다 앞면 문구를 인사말 ↔ 다른 문구로 번갈아 바꾼다. 뒷면(키워드)이 보이는 동안 바꾸고,
  // 앞면이 다시 보일 때 글자가 다시 올라오게 한다.
  (function() {
    const front = document.querySelector('.intro-card-front[data-intro-msgs]');
    const flipper = document.querySelector('.intro-flipper');
    if (!front || !flipper) return;
    let msgs;
    try { msgs = JSON.parse(front.dataset.introMsgs); } catch (e) { return; }
    const slots = front.querySelectorAll('[data-intro-msg]');
    let idx = 0, timer = null;
    function replay() {
      front.querySelectorAll('.intro-title-line1, .intro-title-line2, .intro-subtitle').forEach(el => {
        el.style.animation = 'none'; void el.offsetWidth; el.style.animation = '';
      });
    }
    function onCycle(first) {
      if (!first) replay();
      clearTimeout(timer);
      // 13.5초 = 뒷면이 보이는 한가운데(9~17.1초) · 처음에는 이미 흐른 시간만큼 뺀다(스크립트보다 애니메이션이 먼저 시작)
      const anim = flipper.getAnimations().find(a => a.animationName === 'introFlip');
      const into = first && anim && anim.currentTime != null ? anim.currentTime % 18000 : 0;
      timer = setTimeout(() => {
        idx = (idx + 1) % msgs.length;
        slots.forEach(s => { s.textContent = msgs[idx][+s.dataset.introMsg]; });
      }, Math.max(0, 13500 - into));
    }
    onCycle(true);
    flipper.addEventListener('animationiteration', e => { if (e.target === flipper) onCycle(false); });
  })();
