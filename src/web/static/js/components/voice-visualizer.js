/**
 * Prisma 3D Rainbow Voice Visualizer Component (6 Canvas Styles)
 */
function getPrismaVoiceVizStyle() {
  const saved = localStorage.getItem('prisma_voice_viz_style') || 'liquid_orb';
  if (saved === 'prism_aperture') return 'liquid_orb';
  return PRISMA_VOICE_VIZ_STYLES.some(s => s.id === saved) ? saved : 'liquid_orb';
}

function setVoiceVizPreviewMode(mode) {
  _voiceVizPreviewMode = mode || 'speaking';
  document.querySelectorAll('.voice-viz-mode-btn').forEach(btn => {
    btn.classList.toggle('active', btn.getAttribute('data-vpm') === _voiceVizPreviewMode);
  });
}

function syncPrismaVoiceVizControls(styleId) {
  const active = styleId || getPrismaVoiceVizStyle();
  const selMain = document.getElementById('voiceCfgVizStyle');
  if (selMain) selMain.value = active;
  const selQuick = document.getElementById('vqsVizStyle');
  if (selQuick) selQuick.value = active;
  document.querySelectorAll('#voiceVizStylePicker .voice-viz-pill').forEach(btn => {
    btn.classList.toggle('active', btn.getAttribute('data-viz') === active);
  });
}

function setPrismaVoiceVizStyle(styleId, silent) {
  const normalized = styleId === 'prism_aperture' ? 'liquid_orb' : styleId;
  const valid = PRISMA_VOICE_VIZ_STYLES.find(s => s.id === normalized);
  const chosen = valid ? valid.id : 'liquid_orb';
  localStorage.setItem('prisma_voice_viz_style', chosen);
  syncPrismaVoiceVizControls(chosen);
  if (!silent && typeof toast === 'function') {
    toast('เปลี่ยนสไตล์ภาพเสียงเป็น ' + (valid ? valid.label : chosen), 'info');
  }
}

// Helper: smooth quadratic spline through point array [[x,y], ...]

function renderPrismaVoiceVisualizer(ctx, w, h, st) {
  ctx.clearRect(0, 0, w, h);
  const style = st.style || getPrismaVoiceVizStyle();
  if (style === 'prism_beam') return _drawPrismBeamViz(ctx, w, h, st);
  if (style === 'crystal_core') return _drawCrystalCoreViz(ctx, w, h, st);
  if (style === 'hybrid_prism_wave') return _drawHybridPrismWaveViz(ctx, w, h, st);
  if (style === 'cosmic_halo') return _drawCosmicHaloViz(ctx, w, h, st);
  if (style === 'classic_wave') return _drawClassicWaveViz(ctx, w, h, st);
  return _drawLiquidOrbViz(ctx, w, h, st);
}


function startPrismaVoiceCanvas() {
  if (prismaVoice.anim) return;
  syncPrismaVoiceVizControls(getPrismaVoiceVizStyle());
  const draw = () => {
    const isLight = document.documentElement.getAttribute('data-theme') === 'light';
    const activeStyle = getPrismaVoiceVizStyle();

    if (prismaVoice.open) {
      const c = document.getElementById('prismaVoiceCanvas');
      if (c) {
        const dpr = Math.min(window.devicePixelRatio || 1, 2);
        const rect = c.getBoundingClientRect();
        const cssW = Math.max(260, Math.round(rect.width || 380));
        const cssH = Math.max(150, Math.round(rect.height || 220));
        if (c.width !== Math.round(cssW * dpr) || c.height !== Math.round(cssH * dpr)) {
          c.width = Math.round(cssW * dpr);
          c.height = Math.round(cssH * dpr);
        }
        const ctx = c.getContext('2d');
        ctx.save();
        ctx.scale(dpr, dpr);

        const isSpeaking = !!(typeof prismaLiveEngine !== 'undefined' && (prismaLiveEngine.isSpeaking || (prismaLiveEngine.activeSources && prismaLiveEngine.activeSources.length > 0)));
        const rawMic = (typeof prismaLiveEngine !== 'undefined' && prismaVoice.micOn && !isSpeaking) ? (prismaLiveEngine.micLevel || 0) : 0;
        if (typeof prismaLiveEngine !== 'undefined') prismaLiveEngine.micLevel = rawMic * 0.88;
        // Extra silky smoothing for organic fluid motion
        prismaVoice.smoothMic = (prismaVoice.smoothMic || 0) * 0.88 + rawMic * 0.12;
        const micLvl = prismaVoice.smoothMic;

        const speed = isSpeaking ? 0.058 : (prismaVoice.mode === 'thinking' ? 0.052 : (prismaVoice.micOn ? (0.028 + micLvl * 0.038) : 0.014));
        prismaVoice.t += speed;

        const targetAmp = isSpeaking
          ? (24 + Math.sin(prismaVoice.t * 1.9) * 8 + Math.cos(prismaVoice.t * 3.1) * 5)
          : (prismaVoice.mode === 'thinking' ? 20 : (prismaVoice.micOn ? (10 + micLvl * 26) : 5.5));
        prismaVoice.smoothAmp = (prismaVoice.smoothAmp || 10) * 0.90 + targetAmp * 0.10;

        renderPrismaVoiceVisualizer(ctx, cssW, cssH, {
          style: activeStyle,
          t: prismaVoice.t,
          amp: prismaVoice.smoothAmp,
          micLvl,
          isSpeaking,
          mode: prismaVoice.mode || 'idle',
          isLight,
        });
        ctx.restore();
      }
    }

    // Live mini-preview inside Settings modal when open
    const smOv = document.getElementById('settingsModalOverlay');
    if (smOv && smOv.classList.contains('open')) {
      const pc = document.getElementById('voiceCfgVizPreview');
      if (pc) {
        const pr = pc.getBoundingClientRect();
        if (pr.width > 40 && pr.height > 40) {
          const dpr = Math.min(window.devicePixelRatio || 1, 2);
          const pw = Math.round(pr.width), ph = Math.round(pr.height);
          if (pc.width !== Math.round(pw * dpr) || pc.height !== Math.round(ph * dpr)) {
            pc.width = Math.round(pw * dpr);
            pc.height = Math.round(ph * dpr);
          }
          const pctx = pc.getContext('2d');
          pctx.save();
          pctx.scale(dpr, dpr);
          const pSpeaking = _voiceVizPreviewMode === 'speaking';
          const pListening = _voiceVizPreviewMode === 'listening';
          _voiceVizPreviewT += pSpeaking ? 0.054 : (_voiceVizPreviewMode === 'thinking' ? 0.048 : 0.032);
          const pMic = pListening ? (0.24 + 0.18 * Math.abs(Math.sin(_voiceVizPreviewT * 1.4))) : 0;
          const pAmp = pSpeaking
            ? (20 + Math.sin(_voiceVizPreviewT * 1.8) * 6.5)
            : (_voiceVizPreviewMode === 'thinking' ? 16 : (11 + pMic * 16));
          renderPrismaVoiceVisualizer(pctx, pw, ph, {
            style: activeStyle,
            t: _voiceVizPreviewT,
            amp: pAmp,
            micLvl: pMic,
            isSpeaking: pSpeaking,
            mode: _voiceVizPreviewMode,
            isLight,
          });
          pctx.restore();
        }
      }
    }

    prismaVoice.anim = requestAnimationFrame(draw);
  };
  prismaVoice.anim = requestAnimationFrame(draw);
}

// Keep Top Profile/Session Bar synced & auto-open 3D Map when AI touches files!
setInterval(() => {
  if (document.hidden) return;
  try {
    renderTopProfileAndSessionBar();
    if (prismaVoice.open) renderVoiceOverlayMessages();
    const ex = lastStateCache && lastStateCache.execution;
    if (ex && (ex.is_running || ex.active) && Array.isArray(ex.tool_traces)) {
      const hasFileTool = ex.tool_traces.some(tr => {
        const tn = String(tr.tool || tr.name || '').toLowerCase();
        return tn.includes('file') || tn.includes('patch') || tn.includes('edit') || tn.includes('write');
      });
      if (hasFileTool && prisma3D.open && prismaStageState.mode === 'map') {
        // v305: Never auto-open 3D Map on file tools; update silently only if user already opened 3D Map
        loadPrisma3DMapData(false);
      }
    }
  } catch (_) {}
}, 2200);


