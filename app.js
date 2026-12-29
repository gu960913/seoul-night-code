/* ==========================================================================
   seoul.night.code — free demo gallery
   Vanilla JavaScript. No dependencies, no analytics, no cookies.
   --------------------------------------------------------------------------
   ▶ 실제 핸들이 확정되면 아래 SITE_CONFIG의 handle / instagramUrl 두 줄만 바꾸면
     히어로, 헤더, 푸터, 탭 제목, 인스타 링크가 한 번에 바뀝니다.
   ========================================================================== */

const SITE_CONFIG = {
  /* 화면·탭 제목에 쓰이는 핸들. 실제 계정을 만든 뒤 이 한 줄을 고치세요. */
  handle: "@seoul.night.code",

  /* 히어로 한 줄 소개 (양끝 따옴표 포함) */
  tagline: '"I paint Seoul & sound with Python."',

  /* 인스타그램 주소. 비워 두면 handle에서 자동으로 만듭니다. */
  instagramUrl: "https://www.instagram.com/seoul.night.code/",

  /* 외부 Pro Pack 판매처 (Gumroad). 사이트 안에는 결제 코드가 없습니다. */
  gumroadUrl: "https://gumroad.com/YOUR_HANDLE",

  /* 추천·제휴 링크. 채우면 첫머리 안내 줄에 링크가 붙습니다.
     2026-12-26 Pickle 초대링크 입력, 2026-12-29 모든 초대장 소진으로 마감되어 링크 비움 */
  referralUrl: "",

  /* 추천 링크가 없을 때(마감 등) 첫머리 안내 줄에 링크 대신 보여 줄 상태 문구 */
  referralStatus: "Pickle invite link: currently full (all invites used) as of 2026-12-29.",

  /* 첫머리 공정위·FTC 기준 대가성 안내 문구 (referralUrl이 비어 있어도 항상 표시) */
  referralDisclosure:
    "Referral link disclosure: Some links on this page may be referral links. If you sign up through one, I may receive a small reward at no extra cost to you.",
};

/* ───────────────────────── 작품 데이터 (모달 내용) ───────────────────────── */

const SNIPPET_SEOUL = [
  'def neon_color(t):',
  '    """Tower lights drift through cyan, violet, pink and gold."""',
  '    p = (t / LOOP % 1.0) * len(NEON)',
  '    i = int(p) % len(NEON)',
  '    f = p - int(p)',
  '    f = f * f * (3.0 - 2.0 * f)',
  '    return _mix(NEON[i], NEON[(i + 1) % len(NEON)], f)',
  '',
  '# ...and every frame the Han River mirrors the city above it',
  'wave = TAU * (d * 0.62 + self.water_phase[c] - 2.0 * t / LOOP)',
  'streak = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(wave))',
  'L = e * streak + shore',
  'ch = WATER_CHARS[_level(L)]          # " .~≈≋"',
].join("\n");

const SNIPPET_BLOOM = [
  'def bloom(frame, t, sr=44100, n_fft=2048):',
  '    """sound wave -> bloom, tunnel, snow (3D)"""',
  '    mag = np.abs(np.fft.rfft(frame * np.hanning(n_fft)))',
  '    freqs = np.fft.rfftfreq(n_fft, 1 / sr)',
  '',
  '    low  = band(mag, freqs,   20,   200)   # bass  -> flame',
  '    mid  = band(mag, freqs,  200,  2000)   # chord -> petals',
  '    high = band(mag, freqs, 2000, 12000)   # bell  -> snowflake',
  '',
  '    R = 90 + 240 * low                     # bloom radius',
  '    k = 5 + int(mid * 4)                   # petal count',
  '    spin = 0.35 * t + 1.2 * mid_acc        # spiral twist',
].join("\n");

const WORKS = {
  "01": {
    num: "#01",
    kicker: "3d parallax · 60 fps",
    title: "Seoul Night",
    sub: "(Namsan & Han River · 60fps 3D)",
    path: "~/seoul.night.code/#01",
    desc:
      "A 90 × 48 character postcard of Seoul after dark, rendered as a 60 fps 3D-parallax reel with its own synthesised stereo soundtrack: a push-in over the Han River, neon bursts and beat-synced fireworks at N Seoul Tower, then petals spiralling past the lens. No images, no samples — one .py file. The free 72 × 40 terminal edition is the download below.",
    specs: [
      ["reel", "1080 × 1920 · 60 fps · stereo audio · 7.5 s loop"],
      ["camera", "3D parallax · 3 acts (river run → neon burst → petal warp)"],
      ["audio", "synthesised in code · 96 BPM · 12 beats"],
      ["canvas", "90 × 48 chars · 96 half-block rows · truecolor"],
      ["free script", "72 × 40 terminal edition · Python 3 stdlib only"],
    ],
    video: "assets/seoul_namsan_reel_v2.mp4",
    poster: "assets/seoul_namsan_preview_v2.png",
    muted: false,
    note: "sound on · 1080 × 1920 · 60 fps · stereo audio · 7.5 s loop · the actual reel video",
    run: "python3 seoul_namsan_ascii.py",
    download: "assets/seoul_namsan_ascii.py",
    downloadName: "seoul_namsan_ascii.py",
    snippetFile: "seoul_namsan_ascii.py · core excerpt",
    snippet: SNIPPET_SEOUL,
    fallbackMsg: "Run command copied — save seoul_namsan_ascii.py, then paste it in your terminal.",
  },
  "02": {
    num: "#02",
    kicker: "real audio · 60 fps",
    title: "Sound Wave → Bloom",
    sub: "(60fps Real Audio)",
    path: "~/seoul.night.code/#02",
    desc:
      "A lo-fi music-box track is synthesised from sine waves in code, then read back with a real FFT at 60 frames per second. Bass lights the embers and opens the bloom, mids grow petals and spiral arms, highs scatter snowflakes and an aurora. Zero samples, zero copyrighted audio.",
    specs: [
      ["runtime", "Python 3 · numpy · Pillow · ffmpeg"],
      ["analysis", "real FFT 2048 · 60 fps · 44.1 kHz"],
      ["mapping", "low → flame · mid → petals · high → snow"],
      ["reel", "1080 × 1920 · 7.5 s · 60 fps · stereo AAC"],
      ["audio", "synthesised in code — no samples"],
    ],
    video: "assets/music_wave_reel_pickle.mp4",
    poster: "assets/music_wave_preview_pickle.png",
    muted: false,
    note: "sound on · 1080 × 1920 · 7.5 s · 60 fps · stereo audio",
    run: "python3 music_wave_art.py",
    download: "assets/music_wave_art.py",
    downloadName: "music_wave_art.py",
    snippetFile: "music_wave_art.py · core excerpt",
    snippet: SNIPPET_BLOOM,
    fallbackMsg: "Run command copied — needs numpy, Pillow and ffmpeg. Paste it in your terminal.",
  },
};

/* ───────────────────────── helpers ───────────────────────── */

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

function esc(s) {
  return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function deriveInstagram(handle) {
  const bare = String(handle || "").replace(/^@/, "").trim();
  return bare ? "https://www.instagram.com/" + bare + "/" : "#";
}

/* ───────────────────────── 1. config binding ───────────────────────── */

function bindConfig() {
  const cfg = SITE_CONFIG;
  const handle = (cfg.handle || "").trim() || "@seoul.night.code";
  const tagline = (cfg.tagline || "").trim();
  const igUrl = (cfg.instagramUrl || "").trim() || deriveInstagram(handle);

  $$('[data-bind="handle"]').forEach((el) => { el.textContent = handle; });
  $$('[data-bind="tagline"]').forEach((el) => { el.textContent = tagline; });
  $$('[data-bind="instagramLink"]').forEach((el) => { el.setAttribute("href", igUrl); });
  $$('[data-bind="gumroadLink"]').forEach((el) => {
    el.setAttribute("href", (cfg.gumroadUrl || "").trim() || "#");
  });
  $$('[data-bind="referralDisclosure"]').forEach((el) => {
    if (cfg.referralDisclosure) el.textContent = cfg.referralDisclosure;
  });

  const referralLinks = $$('[data-bind="referralLink"]');
  const referralStatus = $$('[data-bind="referralStatus"]');
  const refUrl = (cfg.referralUrl || "").trim();
  referralLinks.forEach((el) => {
    if (refUrl) {
      el.setAttribute("href", refUrl);
      el.hidden = false;
    } else {
      el.removeAttribute("href");
      el.hidden = true;
    }
  });
  referralStatus.forEach((el) => {
    const msg = (cfg.referralStatus || "").trim();
    if (!refUrl && msg) {
      el.textContent = msg;
      el.hidden = false;
    } else {
      el.hidden = true;
    }
  });

  const plainTagline = tagline.replace(/^["“]|["”]$/g, "");
  const title = plainTagline ? handle + " — " + plainTagline : handle + " — Python code art";
  document.title = title;

  const ogTitle = $('meta[property="og:title"]');
  if (ogTitle) ogTitle.setAttribute("content", title);
  const ogDesc = $('meta[property="og:description"]');
  if (ogDesc && cfg.referralDisclosure) {
    // description stays about the work; title is the only handle-bearing meta
  }

  const year = $("#year");
  if (year) year.textContent = String(new Date().getFullYear());
}

/* ───────────────────────── 2. hero starfield ───────────────────────── */

function initStarfield() {
  const canvas = $("#starfield");
  if (!canvas || !canvas.getContext) return;
  const ctx = canvas.getContext("2d");
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const COLORS = [
    "255,255,255", "255,255,255", "255,255,255",
    "190,240,255", "64,226,255", "166,118,255", "255,108,190", "255,198,92",
  ];
  let w = 0, h = 0, stars = [], shots = [], raf = 0, visible = true, last = 0;

  function buildStars() {
    const count = Math.max(36, Math.min(220, Math.round((w * h) / 6800)));
    stars = Array.from({ length: count }, () => ({
      x: Math.random() * w,
      y: Math.random() * h * 0.92,
      r: 0.35 + Math.random() * 1.3,
      base: 0.18 + Math.random() * 0.55,
      amp: 0.12 + Math.random() * 0.42,
      spd: 0.35 + Math.random() * 1.5,
      ph: Math.random() * Math.PI * 2,
      c: COLORS[(Math.random() * COLORS.length) | 0],
    }));
  }

  function resize() {
    const rect = canvas.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = rect.width;
    h = rect.height;
    canvas.width = Math.max(1, Math.round(w * dpr));
    canvas.height = Math.max(1, Math.round(h * dpr));
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    buildStars();
  }

  function spawnShot(t) {
    const fromLeft = Math.random() > 0.5;
    const speed = 520 + Math.random() * 260;
    const angle = (Math.random() * 0.18 + 0.2) * Math.PI; // down-right / down-left
    const vx = fromLeft ? Math.cos(angle) * speed : -Math.cos(angle) * speed;
    const vy = Math.sin(angle) * speed * 0.62;
    shots.push({
      x: fromLeft ? w * (0.08 + Math.random() * 0.45) : w * (0.5 + Math.random() * 0.42),
      y: h * (0.04 + Math.random() * 0.3),
      vx, vy,
      born: t,
      life: 0.9 + Math.random() * 0.5,
    });
  }

  function draw(t) {
    ctx.clearRect(0, 0, w, h);
    for (const s of stars) {
      const a = Math.max(0, s.base + s.amp * Math.sin(s.spd * t + s.ph));
      ctx.beginPath();
      ctx.fillStyle = "rgba(" + s.c + "," + a.toFixed(3) + ")";
      ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
      ctx.fill();
      if (s.r > 1.35 && a > 0.5) {
        ctx.beginPath();
        ctx.fillStyle = "rgba(" + s.c + "," + (a * 0.12).toFixed(3) + ")";
        ctx.arc(s.x, s.y, s.r * 3.6, 0, Math.PI * 2);
        ctx.fill();
      }
    }
    for (let i = shots.length - 1; i >= 0; i--) {
      const sh = shots[i];
      const age = t - sh.born;
      if (age > sh.life) { shots.splice(i, 1); continue; }
      const k = age / sh.life;
      const x = sh.x + sh.vx * age;
      const y = sh.y + sh.vy * age;
      const tailX = x - sh.vx * 0.16;
      const tailY = y - sh.vy * 0.16;
      const grad = ctx.createLinearGradient(tailX, tailY, x, y);
      const alpha = Math.sin(Math.PI * k) * 0.85;
      grad.addColorStop(0, "rgba(64,226,255,0)");
      grad.addColorStop(1, "rgba(220,248,255," + alpha.toFixed(3) + ")");
      ctx.strokeStyle = grad;
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      ctx.moveTo(tailX, tailY);
      ctx.lineTo(x, y);
      ctx.stroke();
    }
  }

  function frame(now) {
    if (!visible) { raf = 0; return; }
    const t = now / 1000;
    if (!last) last = t;
    if (t - last > 3.2 && Math.random() < 0.06) { spawnShot(t); last = t; }
    draw(t);
    raf = requestAnimationFrame(frame);
  }

  function start() {
    if (reduce || raf) return;
    raf = requestAnimationFrame(frame);
  }
  function stop() {
    if (raf) cancelAnimationFrame(raf);
    raf = 0;
  }

  resize();
  if (reduce) { draw(0); return; }

  start();
  window.addEventListener("resize", () => { resize(); draw(performance.now() / 1000); });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) stop(); else start();
  });
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => {
        visible = e.isIntersecting;
        if (visible) start(); else stop();
      });
    }, { threshold: 0.02 });
    io.observe(canvas);
  }
}

/* ───────────────────────── 3. hero terminal typing ───────────────────────── */

function initTerminal() {
  const typed = $("#term-typed");
  if (!typed) return;
  const caret = $("#term-caret");
  const outs = $$(".term-out");
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const SCRIPT = [
    { cmd: "python3 seoul_namsan_ascii.py", out: 0 },
    { cmd: "python3 music_wave_art.py --preview", out: 1 },
  ];

  const frameEl = $("#term-frame");
  if (frameEl && !reduce) {
    let n = 64;
    setInterval(() => {
      if (document.hidden) return;
      n = n >= 209 ? 0 : n + 1;
      frameEl.textContent = String(n).padStart(3, "0") + " / 210";
    }, 140);
  }

  if (reduce) {
    typed.textContent = SCRIPT[0].cmd;
    outs.forEach((el, i) => { el.hidden = i !== SCRIPT[0].out; });
    if (caret) caret.style.display = "none";
    return;
  }

  let step = 0;
  let timer = 0;

  function showOut(idx) {
    outs.forEach((el, i) => { el.hidden = i !== idx; });
  }

  function typeCmd() {
    const item = SCRIPT[step];
    let i = 0;
    typed.textContent = "";
    showOut(-1);
    caret.style.visibility = "visible";

    timer = window.setInterval(() => {
      i += 1;
      typed.textContent = item.cmd.slice(0, i);
      if (i >= item.cmd.length) {
        window.clearInterval(timer);
        timer = window.setTimeout(() => {
          showOut(item.out);
          timer = window.setTimeout(() => {
            step = (step + 1) % SCRIPT.length;
            typeCmd();
          }, 5200);
        }, 420);
      }
    }, 46 + Math.random() * 38);
  }

  typeCmd();

  if ("IntersectionObserver" in window) {
    const hero = $(".hero");
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => {
        if (e.isIntersecting) { if (!timer) typeCmd(); }
        else { window.clearTimeout(timer); window.clearInterval(timer); timer = 0; }
      });
    }, { threshold: 0.15 });
    if (hero) io.observe(hero);
  }
}

/* ───────────────────────── 4. python syntax highlight ───────────────────────── */

const PY_KEYWORDS = new Set([
  "def", "return", "for", "in", "if", "else", "elif", "while", "import", "from", "as",
  "and", "or", "not", "with", "lambda", "pass", "raise", "yield", "try", "except",
  "break", "continue", "class", "is", "del", "global", "assert",
]);
const PY_CONSTS = new Set(["True", "False", "None", "self"]);

function highlightPython(code) {
  const re = /("""[\s\S]*?"""|'''[\s\S]*?'''|"[^"\n]*"|'[^'\n]*')|(#[^\n]*)|(\b\d+(?:\.\d+)?\b)|([A-Za-z_][A-Za-z0-9_]*)/g;
  let out = "";
  let last = 0;
  let m;
  while ((m = re.exec(code)) !== null) {
    out += esc(code.slice(last, m.index));
    if (m[1]) {
      out += '<span class="tok-str">' + esc(m[1]) + "</span>";
    } else if (m[2]) {
      out += '<span class="tok-cmt">' + esc(m[2]) + "</span>";
    } else if (m[3]) {
      out += '<span class="tok-num">' + esc(m[3]) + "</span>";
    } else {
      const w = m[4];
      const isCall = /^\s*\(/.test(code.slice(re.lastIndex));
      if (PY_CONSTS.has(w)) out += '<span class="tok-const">' + w + "</span>";
      else if (PY_KEYWORDS.has(w)) out += '<span class="tok-kw">' + w + "</span>";
      else if (isCall) out += '<span class="tok-fn">' + w + "</span>";
      else out += esc(w);
    }
    last = re.lastIndex;
  }
  out += esc(code.slice(last));
  return out;
}

/* ───────────────────────── 5. clipboard + toast ───────────────────────── */

let toastTimer = 0;
function toast(msg) {
  const el = $("#toast");
  if (!el) return;
  el.textContent = msg;
  el.classList.add("is-on");
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => el.classList.remove("is-on"), 3400);
}

function copyText(text) {
  if (navigator.clipboard && window.isSecureContext) {
    return navigator.clipboard.writeText(text).catch(() => legacyCopy(text));
  }
  return legacyCopy(text);
}

function legacyCopy(text) {
  return new Promise((resolve, reject) => {
    try {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.top = "-1000px";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      ta.setSelectionRange(0, text.length);
      const ok = document.execCommand("copy");
      document.body.removeChild(ta);
      if (ok) resolve(); else reject(new Error("copy rejected"));
    } catch (err) {
      reject(err);
    }
  });
}

/* ───────────────────────── 6. modal / lightbox ───────────────────────── */

let lastFocused = null;
let activeWork = null;

function buildModal() {
  const modal = $("#work-modal");
  if (!modal) return;
  const win = $(".modal__window", modal);
  const video = $("#modal-video");

  function open(id) {
    const work = WORKS[id];
    if (!work) return;
    activeWork = work;
    lastFocused = document.activeElement;

    $("#modal-path").textContent = work.path;
    $("#modal-kicker").textContent = work.kicker;
    $("#modal-title").textContent = work.title;
    const subEl = $("#modal-sub");
    if (subEl) subEl.textContent = work.sub || "";
    $("#modal-desc").textContent = work.desc;

    const specs = $("#modal-specs");
    specs.innerHTML = "";
    work.specs.forEach(([k, v]) => {
      const row = document.createElement("div");
      const dt = document.createElement("dt");
      const dd = document.createElement("dd");
      dt.textContent = k;
      dd.textContent = v;
      row.appendChild(dt);
      row.appendChild(dd);
      specs.appendChild(row);
    });

    $("#modal-snippet-file").textContent = work.snippetFile;
    $("#modal-snippet").innerHTML = highlightPython(work.snippet);

    const dl = $("#modal-download");
    dl.setAttribute("href", work.download);
    dl.setAttribute("download", work.downloadName);

    const run = $("#modal-run");
    run.textContent = work.run;

    const copyBtn = $("#modal-copy");
    copyBtn.dataset.run = work.run;
    copyBtn.dataset.msg = work.fallbackMsg;

    $("#modal-stage-note").textContent = work.note;

    video.pause();
    video.poster = work.poster;
    video.muted = !!work.muted;
    video.defaultMuted = !!work.muted;
    video.volume = 1;
    video.src = work.video;
    video.load();

    modal.hidden = false;
    document.documentElement.style.overflow = "hidden";
    document.body.classList.add("modal-open");

    const playAttempt = video.play();
    if (playAttempt && typeof playAttempt.catch === "function") {
      playAttempt.catch(() => { /* autoplay blocked: the controls are visible */ });
    }

    window.setTimeout(() => {
      const closeBtn = $(".modal__close", modal);
      if (closeBtn) closeBtn.focus({ preventScroll: true });
    }, 30);
  }

  function close() {
    if (modal.hidden) return;
    video.pause();
    video.removeAttribute("src");
    video.load();
    modal.hidden = true;
    document.documentElement.style.overflow = "";
    document.body.classList.remove("modal-open");
    activeWork = null;
    if (lastFocused && typeof lastFocused.focus === "function") {
      lastFocused.focus({ preventScroll: true });
    }
    lastFocused = null;
  }

  $$("[data-open-work]").forEach((btn) => {
    btn.addEventListener("click", () => open(btn.getAttribute("data-open-work")));
  });
  $$("[data-close-modal]", modal).forEach((el) => el.addEventListener("click", close));

  $("#modal-copy").addEventListener("click", (e) => {
    const btn = e.currentTarget;
    const text = btn.dataset.run || (activeWork && activeWork.run) || "";
    if (!text) return;
    copyText(text).then(
      () => toast("Copied: " + text + "  ✓"),
      () => toast("Copy blocked — select the command below and copy it.")
    );
  });

  document.addEventListener("keydown", (e) => {
    if (modal.hidden) return;
    if (e.key === "Escape") { e.preventDefault(); close(); return; }
    if (e.key === "Tab") {
      const focusables = $$(
        'button, [href], video[controls], [tabindex]:not([tabindex="-1"])',
        win
      ).filter((el) => !el.disabled && el.offsetParent !== null);
      if (!focusables.length) return;
      const first = focusables[0];
      const lastEl = focusables[focusables.length - 1];
      if (e.shiftKey && (document.activeElement === first || document.activeElement === win)) {
        e.preventDefault(); lastEl.focus();
      } else if (!e.shiftKey && document.activeElement === lastEl) {
        e.preventDefault(); first.focus();
      }
    }
  });

  // pause the reel when the tab is hidden; resume when it comes back and modal is open
  document.addEventListener("visibilitychange", () => {
    if (modal.hidden) return;
    if (document.hidden) video.pause();
    else {
      const p = video.play();
      if (p && typeof p.catch === "function") p.catch(() => {});
    }
  });
}

/* ───────────────────────── boot ───────────────────────── */

function boot() {
  bindConfig();
  initStarfield();
  initTerminal();
  buildModal();
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", boot);
} else {
  boot();
}
