/* ============================================================================
   PRISMA: 10 PURE-SVG WIREFRAME PRISM LOADING ANIMATIONS
   Code-crafted vector geometric prisms (zero pasted images) with selectable styles.
   ============================================================================ */
(function () {
  const STORAGE_KEY = 'zbb_prism_loader';
  let _uidSeq = 0;

  const PRISMA_LOADER_PRESETS = [
    {
      id: 'orbit-dash',
      name: 'Wireframe Gap Orbit',
      desc: 'ลายเส้นปริซึมมีช่องว่างวิ่งวนรอบ + ขยับขึ้นลง',
    },
    {
      id: 'spin-bounce',
      name: 'Neon Spin & Bounce',
      desc: 'ลายเส้นสีรุ้งปริซึมหมุน 3 มิติ + เด้งสปริง',
    },
    {
      id: 'rainbow-ring',
      name: 'Prism + Rainbow Ring',
      desc: 'ปริซึมหมุนกลางวงสีรุ้งที่มีช่องว่างวนรอบ',
    },
    {
      id: 'shatter-burst',
      name: 'Bounce & Shatter',
      desc: 'ปริซึมขยับขึ้นลงแล้วแยกชิ้นผลึกแตกตัว',
    },
    {
      id: 'laser-draw',
      name: 'Laser Trace Draw',
      desc: 'เส้นแสงนีออนวาดโครงปริซึมวนลูปต่อเนื่อง',
    },
    {
      id: 'double-helix',
      name: 'Dual Counter-Orbit',
      desc: 'ปริซึมซ้อน 2 ชั้นหมุนสวนทางกัน',
    },
    {
      id: 'spectrum-beam',
      name: 'Spectrum Refraction',
      desc: 'ปริซึมหักเหแสงเป็นลำแสงสีรุ้ง 3 แฉก',
    },
    {
      id: 'gyro-rings',
      name: 'Gyroscope 3D Orbit',
      desc: 'แกนปริซึมหมุนในวงแหวนไจโรสโคป 3 มิติ',
    },
    {
      id: 'pulse-glitch',
      name: 'Cyber RGB Wireframe',
      desc: 'ลายเส้นปริซึมไซเบอร์แยกชั้นสี RGB กระพริบ',
    },
    {
      id: 'holo-float',
      name: 'Hologram Levitate',
      desc: 'ปริซึมโฮโลแกรมลอยตัวเหนือคลื่นวงแหวน',
    },
  ];

  function getActivePrismLoaderId() {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved && PRISMA_LOADER_PRESETS.some((p) => p.id === saved)) {
        return saved;
      }
    } catch (_) {}
    const attr = document.documentElement.getAttribute('data-prism-loader');
    if (attr && PRISMA_LOADER_PRESETS.some((p) => p.id === attr)) return attr;
    return 'orbit-dash';
  }

  function buildPrismLoaderSvg(presetId, sizePx) {
    const id = PRISMA_LOADER_PRESETS.some((p) => p.id === presetId) ? presetId : 'orbit-dash';
    const uid = 'pl_' + (++_uidSeq);
    const sz = sizePx || 24;
    const sw = sz <= 16 ? 1.8 : 1.6;

    // 3D triangular wireframe prism coordinates in 24x24 viewBox (matching hand-drawn 3D prism geometry)
    const prismWire = `
      <polygon points="12,3 20,7.8 12,11.6 4,7.8" fill="none" stroke="url(#${uid}_g1)" stroke-width="${sw}" stroke-linejoin="round"/>
      <polygon points="4,7.8 12,11.6 12,21 4,16.5" fill="none" stroke="url(#${uid}_g1)" stroke-width="${sw}" stroke-linejoin="round"/>
      <polygon points="20,7.8 12,11.6 12,21 20,16.5" fill="none" stroke="url(#${uid}_g2)" stroke-width="${sw}" stroke-linejoin="round"/>
    `;

    const defs = `
      <defs>
        <linearGradient id="${uid}_g1" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#38bdf8"/>
          <stop offset="50%" stop-color="#818cf8"/>
          <stop offset="100%" stop-color="#e879f9"/>
        </linearGradient>
        <linearGradient id="${uid}_g2" x1="100%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stop-color="#22d3ee"/>
          <stop offset="50%" stop-color="#c084fc"/>
          <stop offset="100%" stop-color="#fb7185"/>
        </linearGradient>
        <linearGradient id="${uid}_rb" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#ef4444"/>
          <stop offset="22%" stop-color="#f59e0b"/>
          <stop offset="45%" stop-color="#10b981"/>
          <stop offset="70%" stop-color="#38bdf8"/>
          <stop offset="100%" stop-color="#c084fc"/>
        </linearGradient>
      </defs>`;

    let body = '';
    switch (id) {
      case 'orbit-dash':
        body = `
          <g class="pl-float">
            <polygon class="pl-dash-flow" points="12,2.5 20.5,7.5 20.5,16.5 12,21.5 3.5,16.5 3.5,7.5"
              fill="none" stroke="url(#${uid}_g1)" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round"
              stroke-dasharray="14 6 8 6"/>
            <path class="pl-dash-flow-rev" d="M3.5,7.5 L12,11.8 L20.5,7.5 M12,11.8 L12,21.5"
              fill="none" stroke="url(#${uid}_g2)" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round"
              stroke-dasharray="10 5"/>
          </g>`;
        break;

      case 'spin-bounce':
        body = `
          <g class="pl-spin-bounce">
            ${prismWire}
            <circle cx="12" cy="11.6" r="1.4" fill="#e879f9" opacity="0.85"/>
          </g>`;
        break;

      case 'rainbow-ring':
        body = `
          <circle class="pl-ring-spin" cx="12" cy="12" r="10.2"
            fill="none" stroke="url(#${uid}_rb)" stroke-width="${sw}" stroke-linecap="round"
            stroke-dasharray="20 8 10 8 14 8"/>
          <g class="pl-core-spin">
            <polygon points="12,5.2 17.8,8.8 12,11.6 6.2,8.8" fill="none" stroke="url(#${uid}_g1)" stroke-width="${sw}" stroke-linejoin="round"/>
            <path d="M6.2,8.8 L6.2,15.4 L12,18.8 L17.8,15.4 L17.8,8.8 M12,11.6 L12,18.8"
              fill="none" stroke="url(#${uid}_g2)" stroke-width="${sw}" stroke-linejoin="round"/>
          </g>`;
        break;

      case 'shatter-burst':
        body = `
          <g class="pl-shatter-wrap">
            <polygon class="pl-shard-top" points="12,3 19.5,7.5 12,11.2 4.5,7.5"
              fill="rgba(56,189,248,0.12)" stroke="url(#${uid}_g1)" stroke-width="${sw}" stroke-linejoin="round"/>
            <polygon class="pl-shard-left" points="4.5,7.5 12,11.2 12,20.5 4.5,16"
              fill="rgba(129,140,248,0.12)" stroke="url(#${uid}_g1)" stroke-width="${sw}" stroke-linejoin="round"/>
            <polygon class="pl-shard-right" points="19.5,7.5 12,11.2 12,20.5 19.5,16"
              fill="rgba(232,121,249,0.14)" stroke="url(#${uid}_g2)" stroke-width="${sw}" stroke-linejoin="round"/>
          </g>`;
        break;

      case 'laser-draw':
        body = `
          <g opacity="0.22">${prismWire}</g>
          <path class="pl-laser-path"
            d="M12,3 L20,7.8 L20,16.5 L12,21 L4,16.5 L4,7.8 Z M4,7.8 L12,11.6 L20,7.8 M12,11.6 L12,21"
            fill="none" stroke="url(#${uid}_rb)" stroke-width="${sw + 0.2}" stroke-linecap="round" stroke-linejoin="round"
            stroke-dasharray="28 62"/>`;
        break;

      case 'double-helix':
        body = `
          <g class="pl-orbit-cw">
            <polygon points="12,2.5 20.5,7.5 20.5,16.5 12,21.5 3.5,16.5 3.5,7.5"
              fill="none" stroke="url(#${uid}_g1)" stroke-width="${sw}" stroke-linejoin="round" stroke-dasharray="16 5"/>
          </g>
          <g class="pl-orbit-ccw">
            <polygon points="12,6 17,9 17,15 12,18 7,15 7,9"
              fill="none" stroke="url(#${uid}_g2)" stroke-width="${sw}" stroke-linejoin="round"/>
            <line x1="12" y1="6" x2="12" y2="18" stroke="#f472b6" stroke-width="1.2" opacity="0.8"/>
          </g>`;
        break;

      case 'spectrum-beam':
        body = `
          <line class="pl-beam-in" x1="1" y1="13" x2="8.5" y2="11.5" stroke="#e0f2fe" stroke-width="1.5" stroke-linecap="round"/>
          <g class="pl-float">
            <polygon points="11.5,4.2 17.5,17.5 5.5,17.5" fill="rgba(56,189,248,0.1)" stroke="url(#${uid}_g1)" stroke-width="${sw}" stroke-linejoin="round"/>
            <line x1="11.5" y1="4.2" x2="11.5" y2="17.5" stroke="url(#${uid}_g2)" stroke-width="1" opacity="0.65"/>
          </g>
          <line class="pl-ray-1" x1="14.5" y1="10.2" x2="23" y2="7.5" stroke="#38bdf8" stroke-width="1.4" stroke-linecap="round"/>
          <line class="pl-ray-2" x1="15.2" y1="12" x2="23" y2="12" stroke="#a855f7" stroke-width="1.4" stroke-linecap="round"/>
          <line class="pl-ray-3" x1="15.8" y1="13.8" x2="23" y2="16.5" stroke="#fb7185" stroke-width="1.4" stroke-linecap="round"/>`;
        break;

      case 'gyro-rings':
        body = `
          <ellipse class="pl-gyro-a" cx="12" cy="12" rx="10" ry="4.2"
            fill="none" stroke="#38bdf8" stroke-width="1.3" stroke-dasharray="18 7" opacity="0.9"/>
          <ellipse class="pl-gyro-b" cx="12" cy="12" rx="10" ry="4.2"
            fill="none" stroke="#e879f9" stroke-width="1.3" stroke-dasharray="16 8" opacity="0.9"/>
          <g class="pl-float">
            <polygon points="12,6.5 16.5,12 12,17.5 7.5,12" fill="rgba(129,140,248,0.18)" stroke="url(#${uid}_g1)" stroke-width="${sw}" stroke-linejoin="round"/>
          </g>`;
        break;

      case 'pulse-glitch':
        body = `
          <g class="pl-glitch-c" opacity="0.72">
            <polygon points="12,3 20,7.8 12,11.6 4,7.8" fill="none" stroke="#22d3ee" stroke-width="${sw}" stroke-linejoin="round"/>
            <path d="M4,7.8 L4,16.5 L12,21 L20,16.5 L20,7.8 M12,11.6 L12,21" fill="none" stroke="#22d3ee" stroke-width="${sw}" stroke-linejoin="round"/>
          </g>
          <g class="pl-glitch-m" opacity="0.72">
            <polygon points="12,3 20,7.8 12,11.6 4,7.8" fill="none" stroke="#f43f5e" stroke-width="${sw}" stroke-linejoin="round"/>
            <path d="M4,7.8 L4,16.5 L12,21 L20,16.5 L20,7.8 M12,11.6 L12,21" fill="none" stroke="#f43f5e" stroke-width="${sw}" stroke-linejoin="round"/>
          </g>
          <g class="pl-float">${prismWire}</g>`;
        break;

      case 'holo-float':
      default:
        body = `
          <ellipse class="pl-holo-ring" cx="12" cy="19.5" rx="7.5" ry="2.2" fill="none" stroke="#38bdf8" stroke-width="1.3"/>
          <g class="pl-holo-body">
            <polygon points="12,2.5 19,6.8 12,10.2 5,6.8" fill="rgba(56,189,248,0.12)" stroke="url(#${uid}_g1)" stroke-width="${sw}" stroke-linejoin="round"/>
            <path d="M5,6.8 L5,13.6 L12,17.2 L19,13.6 L19,6.8 M12,10.2 L12,17.2" fill="none" stroke="url(#${uid}_g2)" stroke-width="${sw}" stroke-linejoin="round"/>
          </g>`;
        break;
    }

    return `<svg class="prisma-svg-loader prisma-svg-${id}" viewBox="0 0 24 24" width="${sz}" height="${sz}" aria-hidden="true">${defs}${body}</svg>`;
  }

  function hydratePrismLoaders(rootEl) {
    const scope = rootEl && rootEl.querySelectorAll ? rootEl : document;
    const activeId = getActivePrismLoaderId();
    const nodes = scope.querySelectorAll('.prisma-eq, .sess-eq');
    for (let i = 0; i < nodes.length; i++) {
      const el = nodes[i];
      if (el.closest && el.closest('#prismaLoaderGrid')) continue;
      const isSmall = el.classList.contains('sess-eq');
      if (el.dataset.prismStyle === activeId && el.querySelector('.prisma-svg-loader')) continue;
      el.classList.add('is-svg');
      el.dataset.prismStyle = activeId;
      el.innerHTML = buildPrismLoaderSvg(activeId, isSmall ? 15 : 22);
    }
  }

  function renderPrismLoaderPicker() {
    const grid = document.getElementById('prismaLoaderGrid');
    if (!grid) return;
    const activeId = getActivePrismLoaderId();
    const _tr = (s) => (window.PrismaI18n && typeof window.PrismaI18n.translateText === 'function')
      ? window.PrismaI18n.translateText(s) : s;
    const esc = (s) => String(s || '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    grid.innerHTML = PRISMA_LOADER_PRESETS.map((p, idx) => {
      const isAct = p.id === activeId;
      return `<button type="button" class="prisma-loader-card ${isAct ? 'active' : ''}" onclick="applyPrismLoaderPreset('${p.id}', true)">
        <div class="prisma-loader-preview">${buildPrismLoaderSvg(p.id, 30)}</div>
        <div style="display:flex;align-items:center;justify-content:space-between;gap:4px;width:100%">
          <strong style="font-size:11.5px;text-align:left;line-height:1.25">${idx + 1}. ${esc(p.name)}</strong>
          ${isAct ? '<span style="font-size:11px;color:var(--accent);font-weight:700">✓</span>' : ''}
        </div>
        <span style="font-size:10.5px;color:var(--text-3);line-height:1.3;text-align:left">${esc(_tr(p.desc))}</span>
      </button>`;
    }).join('');
  }

  function applyPrismLoaderPreset(presetId, showToast) {
    const id = PRISMA_LOADER_PRESETS.some((p) => p.id === presetId) ? presetId : 'orbit-dash';
    document.documentElement.setAttribute('data-prism-loader', id);
    try {
      localStorage.setItem(STORAGE_KEY, id);
    } catch (_) {}
    hydratePrismLoaders(document);
    renderPrismLoaderPicker();
    if (showToast && typeof window.toast === 'function') {
      const preset = PRISMA_LOADER_PRESETS.find((p) => p.id === id);
      const _tr = (s) => (window.PrismaI18n && typeof window.PrismaI18n.translateText === 'function')
        ? window.PrismaI18n.translateText(s) : s;
      window.toast(_tr('เปลี่ยนไอคอนโหลดปริซึมเป็น: ') + (preset ? preset.name : id), 'ok');
    }
  }

  // Expose globally
  window.PRISMA_LOADER_PRESETS = PRISMA_LOADER_PRESETS;
  window.getActivePrismLoaderId = getActivePrismLoaderId;
  window.buildPrismLoaderSvg = buildPrismLoaderSvg;
  window.hydratePrismLoaders = hydratePrismLoaders;
  window.renderPrismLoaderPicker = renderPrismLoaderPicker;
  window.applyPrismLoaderPreset = applyPrismLoaderPreset;

  function boot() {
    document.documentElement.setAttribute('data-prism-loader', getActivePrismLoaderId());
    hydratePrismLoaders(document);
    if (typeof MutationObserver !== 'undefined' && document.body) {
      let scheduled = false;
      const obs = new MutationObserver(() => {
        if (scheduled) return;
        scheduled = true;
        requestAnimationFrame(() => {
          scheduled = false;
          hydratePrismLoaders(document);
        });
      });
      obs.observe(document.body, { childList: true, subtree: true });
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();
