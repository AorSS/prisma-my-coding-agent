/**
 * Prisma Group Rooms, Custom Avatars & Quick Controls View
 */
function stopNativeGeminiLive(opts) {
  const _opts = (opts && typeof opts === 'object') ? opts : {};
  const _evSid = prismaLiveEngine.activeSessionId || (lastStateCache && lastStateCache.session_id) || '';
  const _evProf = prismaLiveEngine.activeProfileId || (lastStateCache && lastStateCache.active_profile) || 'prisma';
  let flushPromise = Promise.resolve();
  if (prismaLiveEngine.pendingUserText || prismaLiveEngine.pendingAssistantText) {
    flushPromise = Promise.resolve(_flushVoiceTurnToSession(prismaLiveEngine.activeSessionId)).catch(() => {});
  }
  if (!_opts.keepReconnectCounter) {
    prismaLiveEngine._reconnectAttempts = 0;
  }
  if (!prismaLiveEngine.incognito && prismaLiveEngine.connected && _evSid) {
    api('/api/voice/evolve', { method: 'POST', body: JSON.stringify({ profile_id: _evProf, session_id: _evSid }) }).catch(() => {});
  }
  prismaLiveEngine.sessionSeq = (prismaLiveEngine.sessionSeq || 0) + 1;
  prismaLiveEngine.connected = false;
  _stopLivePlaybackQueue();
  if (prismaLiveEngine.procNode) { try { prismaLiveEngine.procNode.onaudioprocess = null; prismaLiveEngine.procNode.disconnect(); } catch (_) {} prismaLiveEngine.procNode = null; }
  if (prismaLiveEngine.stream) { try { prismaLiveEngine.stream.getTracks().forEach(t => t.stop()); } catch (_) {} prismaLiveEngine.stream = null; }
  if (prismaLiveEngine.capCtx) { try { prismaLiveEngine.capCtx.close(); } catch (_) {} prismaLiveEngine.capCtx = null; }

  if (typeof _teardownWebRtcAec3Loopback === 'function') _teardownWebRtcAec3Loopback();
  prismaLiveEngine.outGain = null;
  prismaLiveEngine.outGainCtx = null;
  prismaLiveEngine._outChainWebRtc = null;
  if (prismaLiveEngine.ws) {
    try {
      prismaLiveEngine.ws.onopen = null;
      prismaLiveEngine.ws.onmessage = null;
      prismaLiveEngine.ws.onerror = null;
      prismaLiveEngine.ws.onclose = null;
      prismaLiveEngine.ws.close();
    } catch (_) {}
    prismaLiveEngine.ws = null;
  }
  prismaLiveEngine.isSpeaking = false;
  if (prismaLiveEngine.jobsTimer) { clearInterval(prismaLiveEngine.jobsTimer); prismaLiveEngine.jobsTimer = null; }
  prismaLiveEngine.pendingNotices = [];
  prismaLiveEngine.liveAssistantBubble = null;
  prismaLiveEngine.liveUserBubble = null;
  prismaLiveEngine.turnPcmChunks = [];
  prismaLiveEngine.turnPcmSamples = 0;
  prismaLiveEngine._turnSpeechHang = 0;
  return flushPromise;
}

function _flushPendingVoiceNotices() {
  if (!prismaLiveEngine.connected || !prismaLiveEngine.ws || prismaLiveEngine.ws.readyState !== 1) return;
  const rtcRemMs = Math.max(0, (prismaLiveEngine._serverRtcQueuedUntil || 0) - Date.now());
  if (prismaLiveEngine.isSpeaking || prismaLiveEngine.activeSources.length > 0 || rtcRemMs > 0) {
    if (prismaLiveEngine.pendingNotices.length && !prismaLiveEngine._noticeRetryTimer) {
      prismaLiveEngine._noticeRetryTimer = setTimeout(() => {
        prismaLiveEngine._noticeRetryTimer = null;
        _flushPendingVoiceNotices();
      }, Math.min(4000, Math.max(450, rtcRemMs + 350)));
    }
    return;
  }
  if (!prismaLiveEngine.pendingNotices.length) return;
  const notice = prismaLiveEngine.pendingNotices.shift();
  if (!notice) return;
  try {
    prismaLiveEngine.ws.send(JSON.stringify({ realtimeInput: { text: notice } }));
  } catch (_) {}
}

function _renderVoiceJobsBar(jobs) {
  const bar = document.getElementById('voiceJobsBar');
  if (!bar) return;
  const rawList = Array.isArray(jobs) ? jobs : [];
  prismaLiveEngine.cachedJobs = rawList.slice(0, 10);
  const list = rawList.filter(j => (j.status || 'running') !== 'completed').slice(0, 4);
  if (!list.length) {
    bar.classList.remove('has-jobs');
    bar.innerHTML = '';
    return;
  }
  bar.classList.add('has-jobs');
  bar.innerHTML = list.map(j => {
    const st = j.status || 'running';
    const icon = st === 'running' ? '<i class="ri-flashlight-line"></i>' : (st === 'awaiting_approval' ? '<i class="ri-lock-password-line"></i>' : (st === 'completed' ? '<i class="ri-checkbox-circle-line"></i>' : '<i class="ri-error-warning-line"></i>'));
    const label = st === 'running' ? 'กำลังทำ' : (st === 'awaiting_approval' ? 'รออนุมัติ' : (st === 'completed' ? 'เสร็จแล้ว' : 'ผิดพลาด'));
    const apBtns = st === 'awaiting_approval'
      ? ` <button class="btn btn-success btn-xs" style="height:20px;padding:0 6px;font-size:10.5px" onclick="event.stopPropagation();approveVoiceJobFromUI('${escapeHtml(j.job_id)}',true)">อนุญาต</button>` +
        `<button class="btn btn-danger btn-xs" style="height:20px;padding:0 6px;font-size:10.5px" onclick="event.stopPropagation();approveVoiceJobFromUI('${escapeHtml(j.job_id)}',false)">ปฏิเสธ</button>`
      : '';
    return `<span class="voice-job-chip ${escapeHtml(st)}" onclick="openVoiceJobPreview('${escapeHtml(j.job_id)}')" title="คลิกเพื่อดูผลลัพธ์งานนี้">${icon} ${escapeHtml(j.title || j.job_id)} · ${label}${apBtns}</span>`;
  }).join('');
}

function openVoiceJobPreview(jobId) {
  const j = (prismaLiveEngine.cachedJobs || []).find(x => x.job_id === jobId);
  if (!j) return;
  const body = j.status === 'completed'
    ? (j.result || 'เสร็จเรียบร้อยแล้ว')
    : (j.status === 'error' ? ('⚠️ ' + (j.error || 'เกิดข้อผิดพลาด')) : `กำลังดำเนินการในห้อง ${j.session_id}...

คำสั่ง: ${j.task || ''}`);
  renderVoiceVisualApp({ title: `🎙️ ${j.title || j.job_id}`, mode: 'markdown', content: body });
}

async function approveVoiceJobFromUI(jobId, approved) {
  try {
    await api('/api/voice/jobs/approve', { method: 'POST', body: JSON.stringify({ job_id: jobId, approved: !!approved }) });
    toast(approved ? 'Action approved' : 'Action denied', approved ? 'ok' : 'info');
    pollVoiceJobsOnce();
  } catch (e) { toast(e.message || 'Failed to send approval', 'err'); }
}

async function createVoiceRoom() {
  const title = await prismaDialogPrompt('ชื่อห้องคุยเสียงใหม่ (เว้นว่างเพื่อตั้งอัตโนมัติ)', '');
  if (title === null) return;
  try {
    if (prismaVoice.open && typeof _flushVoiceTurnToSession === 'function') {
      await _flushVoiceTurnToSession();
    }
    const prof = (lastStateCache && lastStateCache.active_profile) || 'prisma';
    const vCh = (typeof getPrismaClientChannel === 'function') ? getPrismaClientChannel(true) : 'web_voice';
    await api('/api/sessions', { method: 'POST', body: JSON.stringify({ title: title.trim() || 'ห้องคุยเสียงใหม่', profile_id: prof, channel: vCh }) });
    if (typeof refreshState === 'function') await refreshState();
    renderTopProfileAndSessionBar();
    renderVoiceOverlayMessages();
    if (prismaVoice.open && typeof startNativeGeminiLive === 'function') {
      startNativeGeminiLive(prof);
    }
    toast('Created new voice room', 'ok');
  } catch (e) { toast(e.message || 'Failed to create room', 'err'); }
}

async function pollVoiceJobsOnce() {
  if (!prismaVoice.open) return;
  try {
    const r = await api('/api/voice/jobs');
    const jobs = (r && Array.isArray(r.jobs)) ? r.jobs : [];
    _renderVoiceJobsBar(jobs);
    for (const j of jobs) {
      if (j.status === 'awaiting_approval' && j.pending_approval) {
        const cmd = j.pending_approval.command || j.pending_approval.path || JSON.stringify(j.pending_approval);
        const apKey = `${j.job_id}:${cmd}`;
        if (!prismaLiveEngine.announcedApprovals.has(apKey)) {
          prismaLiveEngine.announcedApprovals.add(apKey);
          prismaLiveEngine.pendingNotices.push(
            `[SYSTEM_APPROVAL_REQUEST] งาน "${j.title}" (job_id: "${j.job_id}") กำลังขออนุมัติคำสั่ง: ${cmd}
กรุณาถามผู้ใช้ด้วยเสียงสั้นๆ ว่าจะอนุญาตให้รันคำสั่งนี้ไหม และเมื่อผู้ใช้ตอบแล้วให้เรียก approve_voice_job ทันที`
          );
        }
      } else if ((j.status === 'completed' || j.status === 'error') && !prismaLiveEngine.announcedJobs.has(j.job_id)) {
        prismaLiveEngine.announcedJobs.add(j.job_id);
        const summary = j.status === 'completed'
          ? String(j.result || 'ดำเนินการเรียบร้อยแล้ว').slice(0, 1400)
          : ('เกิดข้อผิดพลาด: ' + String(j.error || 'unknown error').slice(0, 600));
        prismaLiveEngine.pendingNotices.push(
          `[SYSTEM_JOB_COMPLETED] งานเบื้องหลัง "${j.title}" (job_id: "${j.job_id}") ทำงานเสร็จแล้ว สถานะ: ${j.status}
ผลลัพธ์:
${summary}
กรุณารายงานสรุปให้ผู้ใช้ฟังด้วยเสียงอย่างกระชับและเป็นธรรมชาติ (หากมีข้อมูลสำคัญ/ตาราง ให้เรียก show_voice_app แสดงบนหน้าจอด้วย)`
        );
      }
    }
    _flushPendingVoiceNotices();
  } catch (_) {}
}

function startVoiceJobsPolling() {
  if (prismaLiveEngine.jobsTimer) clearInterval(prismaLiveEngine.jobsTimer);
  // Mark already-finished historical jobs as announced so opening Voice Mode doesn't replay old jobs
  api('/api/voice/jobs').then(r => {
    const jobs = (r && Array.isArray(r.jobs)) ? r.jobs : [];
    jobs.forEach(j => {
      if (j.status === 'completed' || j.status === 'error') prismaLiveEngine.announcedJobs.add(j.job_id);
    });
    _renderVoiceJobsBar(jobs);
  }).catch(() => {});
  prismaLiveEngine.jobsTimer = setInterval(pollVoiceJobsOnce, 1600);
}

async function startNativeGeminiLive(profileId, opts) {
  const _opts = (opts && typeof opts === 'object') ? opts : {};
  if (typeof stopSpeaking === 'function') stopSpeaking();
  const pendingFlush = stopNativeGeminiLive({ keepReconnectCounter: !!_opts.isAutoReconnect });
  const mySeq = prismaLiveEngine.sessionSeq;
  const lbl = document.getElementById('voiceStatusLbl');
  const pill = document.getElementById('voiceEnginePill');
  try {
    // v239: Guarantee any pending voice turn from a previous call is persisted in SQLite BEFORE fetching setup context
    await pendingFlush;
    if (mySeq !== prismaLiveEngine.sessionSeq || !prismaVoice.open) return false;
    const activeSid = (lastStateCache && lastStateCache.session_id) || '';
    const effProf = profileId || 'prisma';
    prismaLiveEngine.activeSessionId = activeSid;
    prismaLiveEngine.activeProfileId = effProf;
    const resumeKey = `${activeSid}:${effProf}`;
    if (!prismaLiveEngine.resumptionHandles) prismaLiveEngine.resumptionHandles = {};
    if (prismaLiveEngine.incognito) delete prismaLiveEngine.resumptionHandles[resumeKey];
    const vsPayload = { session_id: activeSid, incognito: !!prismaLiveEngine.incognito };
    if (_opts.failedTrackerId && _opts.failedModel) {
      vsPayload.failed_tracker_id = _opts.failedTrackerId;
      vsPayload.failed_model = _opts.failedModel;
      vsPayload.failed_reason = _opts.failedReason || 'ws_closed';
    }
    const sess = await api('/api/profiles/' + encodeURIComponent(effProf) + '/voice-session', { method: 'POST', body: JSON.stringify(vsPayload) });
    if (sess) prismaLiveEngine._lastCreds = { tracker_id: sess.tracker_id || '', model: sess.model || '', loop_count: Number(sess.loop_count || 1) };
    if (mySeq !== prismaLiveEngine.sessionSeq || !prismaVoice.open) return false;
    window._lastNativeVoiceFailReason = '';
    if (!sess || !sess.has_key || (sess.provider !== 'gemini_live' && sess.provider !== 'gemini_native')) {
      const reason = (!sess || !sess.has_key)
        ? 'ยังไม่พบ Gemini API Key (AIza...) สำหรับ Gemini 3.8 Live — กรุณาใส่คีย์ใน ตั้งค่า → โปรไฟล์ & เสียง'
        : ('ผู้ให้บริการเสียงไม่ใช่ gemini_live (' + (sess.provider || '') + ')');
      window._lastNativeVoiceFailReason = reason;
      if (pill) pill.textContent = 'Hybrid Fallback · ' + reason;
      if (lbl) lbl.textContent = reason;
      toast(reason, 'warn');
      return false;
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      const reason = 'ไมโครโฟนสด Gemini 3.8 Live ต้องเปิดผ่าน HTTPS (เช่น Tailscale Serve :8443)';
      window._lastNativeVoiceFailReason = reason;
      if (pill) pill.textContent = _isVoiceLocaleEn() ? 'Hybrid Fallback · HTTPS required' : 'Hybrid Fallback · ต้องเปิดผ่าน HTTPS';
      if (lbl) lbl.textContent = reason;
      toast(reason, 'warn');
      return false;
    }
    const model = sess.model || 'gemini-3.8-live';
    prismaLiveEngine.activeModel = model;
    const isTranscribeOnly = model.includes('transcribe');
    const wsUrl = `${sess.ws_url}?key=${encodeURIComponent(sess.api_key)}`;
    _setVoiceStatusText(lbl, `กำลังเชื่อมต่อ ${model}...`, `Connecting ${model}...`);
    if (pill) pill.textContent = `Gemini Live WebSocket · ${model} · 16kHz/24kHz PCM`;

    const ws = new WebSocket(wsUrl);
    prismaLiveEngine.ws = ws;

    ws.onopen = async () => {
      if (mySeq !== prismaLiveEngine.sessionSeq || prismaLiveEngine.ws !== ws || !prismaVoice.open) {
        try { ws.close(); } catch (_) {}
        return;
      }
      const setupCfg = {
        model: `models/${model}`,
        generationConfig: isTranscribeOnly
          ? { responseModalities: ['TEXT'] }
          : (sess.voice_name
              ? {
                  responseModalities: ['AUDIO'],
                  speechConfig: { voiceConfig: { prebuiltVoiceConfig: { voiceName: sess.voice_name } } },
                }
              : { responseModalities: ['AUDIO'] }),
        inputAudioTranscription: {},
        systemInstruction: { parts: [{ text: sess.system_instruction || 'You are Prisma.' }] },
      };
      if (!isTranscribeOnly) {
        setupCfg.outputAudioTranscription = {};
        if (!_opts.safeMinimalSetup) {
          if (localStorage.getItem('prisma_voice_ctx_compress') !== '0') {
            setupCfg.contextWindowCompression = { slidingWindow: {} };
          }
          const savedHandle = (!prismaLiveEngine.incognito && prismaLiveEngine.resumptionHandles)
            ? prismaLiveEngine.resumptionHandles[resumeKey]
            : '';
          setupCfg.sessionResumption = savedHandle ? { handle: savedHandle } : {};
          if (Array.isArray(sess.tools) && sess.tools.length) {
            setupCfg.tools = sess.tools.filter(t => t && t.functionDeclarations);
          }
        }
      }
      prismaLiveEngine.setupComplete = false;
      ws.send(JSON.stringify({ setup: setupCfg }));
      prismaLiveEngine.connected = true;
      startVoiceJobsPolling();
      const vms = sess.voice_memory_stats || {};
      const pyrTot = (vms.pyramid_counts ? ((vms.pyramid_counts.l1 || 0) + (vms.pyramid_counts.l2 || 0) + (vms.pyramid_counts.l3 || 0)) : 0);
      _setVoiceStatusText(lbl, `เชื่อมต่อ ${model} แล้ว · พูดได้เลย!`, `Connected ${model} · Speak now!`);
      if (pill) {
        const _isDev = (() => { try { return localStorage.getItem('prisma_settings_adv') === '1'; } catch (_) { return false; } })();
        if (_isDev && !prismaLiveEngine.incognito && (pyrTot > 0 || (vms.uncompressed_count || 0) > 0)) {
          pill.style.display = '';
          pill.textContent = _isVoiceLocaleEn() ? `Gemini Live (${model}) · Memory ready (${pyrTot} compressed + ${vms.uncompressed_count || 0} raw)` : `Gemini Live (${model}) · ความจำพร้อม (${pyrTot} ชั้นบีบอัด + ${vms.uncompressed_count || 0} ข้อความสด)`;
        } else {
          pill.style.display = 'none';
        }
      }

      // Start 16kHz PCM mic capture
      try {
        // CRITICAL Mobile Loudspeaker Fix (v177):
        // Android Chrome switches OS audio to MODE_IN_COMMUNICATION (phone earpiece!) whenever echoCancellation: true is requested.
        // In default Speaker Mode, our software Strict Echo Gate already blocks feedback while the bot speaks,
        // so disabling hardware echoCancellation on mobile keeps Android in MODE_NORMAL (true main loudspeaker!).
        const isMobileDevice = /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent || '');
        const useHeadphoneBarge = localStorage.getItem('prisma_voice_headphone_barge') === '1';
        const useWebRtcAec3 = (typeof isWebRtcAec3Enabled === 'function') ? isWebRtcAec3Enabled() : false;
        const useHardwareAec = !isMobileDevice || useHeadphoneBarge || useWebRtcAec3;
        const rawMicMode = localStorage.getItem('prisma_voice_raw_mic') === '1';
        const stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            channelCount: 1,
            echoCancellation: useHardwareAec,
            noiseSuppression: !rawMicMode,
            autoGainControl: !rawMicMode,
          },
        });
        if (mySeq !== prismaLiveEngine.sessionSeq || prismaLiveEngine.ws !== ws || !prismaVoice.open) {
          try { stream.getTracks().forEach(t => t.stop()); } catch (_) {}
          return;
        }
        prismaLiveEngine.stream = stream;
        if (useWebRtcAec3 && typeof _startServerWebRtcBridge === 'function') {
          _startServerWebRtcBridge(stream, mySeq).then(ok => {
            if (ok && mySeq === prismaLiveEngine.sessionSeq && pill) {
              pill.textContent = `Gemini Live (${model}) · Python WebRTC AEC3 (aiortc)`;
            }
          }).catch(() => {});
        }
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        const capCtx = new AudioCtx();
        prismaLiveEngine.capCtx = capCtx;
        if (capCtx.state === 'suspended') { try { await capCtx.resume(); } catch (_) {} }
        const source = capCtx.createMediaStreamSource(stream);
        const silentGain = capCtx.createGain();
        silentGain.gain.value = 0;
        const nativeCapRate = capCtx.sampleRate || 48000;
        prismaLiveEngine.turnWavSampleRate = nativeCapRate;
        prismaLiveEngine._turnSpeechStarted = false;
        const useLegacyMediaChunks = model.includes('2.5') || model.includes('2.0');
        let _audioChunksSent = 0;
        let _bargeFrames = 0;
        let _echoBaselineRms = 0;
        let _bargePreRoll = [];
        let _bargeDropSafetyTimer = null;
        let _lastAudioProcTs = 0;
        const _recordNativeShadowChunk = (floatFrame) => {
          if (prismaLiveEngine.incognito || !floatFrame || !floatFrame.length) return;
          if (!Array.isArray(prismaLiveEngine.turnPcmChunks)) prismaLiveEngine.turnPcmChunks = [];
          const maxSamples = nativeCapRate * 30;
          if ((prismaLiveEngine.turnPcmSamples || 0) >= maxSamples) return;
          const i16 = new Int16Array(floatFrame.length);
          for (let k = 0; k < floatFrame.length; k++) {
            const s = Math.max(-1, Math.min(1, floatFrame[k]));
            i16[k] = s < 0 ? s * 0x8000 : s * 0x7fff;
          }
          prismaLiveEngine.turnPcmChunks.push(i16);
          prismaLiveEngine.turnPcmSamples = (prismaLiveEngine.turnPcmSamples || 0) + i16.length;
        };
        const _sendPcmFrame = (pcmFrame, isSilence) => {
          if (!pcmFrame || !pcmFrame.length || ws.readyState !== 1 || !prismaLiveEngine.setupComplete) return;
          // v247: WebSocket Backpressure Guard — drop stale frames if mobile upload is congested (>32KB queued)
          if (ws.bufferedAmount > 32768 && isSilence) return;
          if (ws.bufferedAmount > 65536) return;
          const b64 = _int16ToBase64(pcmFrame);
          const payload = useLegacyMediaChunks
            ? { realtimeInput: { mediaChunks: [{ mimeType: 'audio/pcm;rate=16000', data: b64 }] } }
            : { realtimeInput: { audio: { mimeType: 'audio/pcm;rate=16000', data: b64 } } };
          ws.send(JSON.stringify(payload));
          _audioChunksSent++;
          if (_audioChunksSent === 1 && pill && !prismaLiveEngine._serverWebRtcActive && !prismaLiveEngine._serverRtcPc) {
            pill.textContent = _isVoiceLocaleEn() ? `Gemini Live (${model}) · Live mic active (${rawMicMode ? 'Raw Mic · ' : ''}16kHz/48kHz)` : `Gemini Live (${model}) · ไมค์สดทำงานปกติ (${rawMicMode ? 'Raw Mic · ' : ''}16kHz/48kHz)`;
          }
        };
        const _onMicFloatFrame = (inData) => {
          if (!prismaLiveEngine.connected || !prismaVoice.micOn || ws.readyState !== 1 || prismaLiveEngine._calibratingAec) return;
          let _sumSq = 0, _cnt = 0;
          for (let i = 0; i < inData.length; i += 16) { _sumSq += inData[i] * inData[i]; _cnt++; }
          const rawRms = Math.sqrt(_sumSq / (_cnt || 1));
          const botActivelyPlaying = prismaLiveEngine.isSpeaking || prismaLiveEngine.activeSources.length > 0;
          const inEchoTail = !botActivelyPlaying && Date.now() < (prismaLiveEngine.echoGuardUntil || 0);
          const botTalking = botActivelyPlaying || inEchoTail;
          const bargeAllowed = (sess.barge_in !== false);
          const headphoneBarge = (localStorage.getItem('prisma_voice_headphone_barge') === '1') && bargeAllowed;
          // v243/v244: Full-duplex barge-in automatically on Desktop (hardware AEC) or Headphone Mode;
          // Software AEC (2-Way Delay Balance + 64-tap NLMS + Residual Suppression) on Mobile Loudspeaker!
          const fullDuplexBarge = bargeAllowed && (!isMobileDevice || headphoneBarge || useWebRtcAec3);
          if (botTalking && !fullDuplexBarge) {
            const aecCfg = (typeof getPrismaAecConfig === 'function') ? getPrismaAecConfig() : { enabled: true };
            let prePcm = null;
            let effRms = rawRms;
            let aecSpeechOverEcho = false;
            const _nowProcMs = (typeof performance !== 'undefined' && performance.now) ? performance.now() : Date.now();
            const _expectedGapMs = (inData.length / (capCtx.sampleRate || 48000)) * 1000;
            const _cpuStutter = _lastAudioProcTs > 0 && (_nowProcMs - _lastAudioProcTs) > (_expectedGapMs * 1.65);
            _lastAudioProcTs = _nowProcMs;
            if (aecCfg.enabled && typeof _aecProcessMicFrame16k === 'function' && typeof _downsampleTo16kFloat32 === 'function') {
              const mic16f = _downsampleTo16kFloat32(inData, capCtx.sampleRate || 48000);
              const aecRes = _aecProcessMicFrame16k(mic16f, _nowProcMs, _cpuStutter);
              prePcm = _float32ToInt16Pcm(aecRes.cleanedFloat16k);
              effRms = aecRes.cleanedRms;
              aecSpeechOverEcho = !!aecRes.userSpeechOverEcho;
            } else {
              prePcm = _downsampleTo16kInt16(inData, capCtx.sampleRate || 48000);
            }
            if (prePcm && prePcm.length) {
              _bargePreRoll.push(prePcm);
              if (_bargePreRoll.length > 3) _bargePreRoll.shift();
            }
            let triggeredSmartBarge = false;
            if (bargeAllowed && aecCfg.enabled) {
              if (inEchoTail) {
                if (effRms >= 0.032) {
                  triggeredSmartBarge = true;
                }
              } else {
                _echoBaselineRms = _echoBaselineRms ? Math.min(0.14, _echoBaselineRms * 0.88 + rawRms * 0.12) : Math.min(0.10, Math.max(0.02, rawRms));
                const smartThresh = Math.max(0.085, _echoBaselineRms * 2.15);
                if (aecSpeechOverEcho && effRms >= 0.068 && rawRms >= smartThresh * 0.65) {
                  _bargeFrames++;
                } else {
                  _bargeFrames = Math.max(0, _bargeFrames - 1);
                }
                if (_bargeFrames >= 2) {
                  triggeredSmartBarge = true;
                }
              }
            }
            if (!triggeredSmartBarge) {
              prismaLiveEngine.micLevel = 0;
              return;
            }
            _bargeFrames = 0;
            _echoBaselineRms = 0;
            prismaLiveEngine.echoGuardUntil = 0;
            if (botActivelyPlaying) {
              if (typeof _stopLivePlaybackQueue === 'function') _stopLivePlaybackQueue();
              prismaLiveEngine.dropAudioUntilNextTurn = true;
              prismaLiveEngine.liveAssistantBubble = null;
              if (_bargeDropSafetyTimer) clearTimeout(_bargeDropSafetyTimer);
              _bargeDropSafetyTimer = setTimeout(() => {
                prismaLiveEngine.dropAudioUntilNextTurn = false;
                _bargeDropSafetyTimer = null;
              }, 2400);
              _setVoiceStatusText(lbl, 'กำลังฟังคุณพูดแทรก...', 'Listening (barge-in)...');
            }
            prismaVoice.mode = 'listening';
            prismaLiveEngine.micLevel = Math.min(1, effRms * 6.5);
            prismaLiveEngine._turnSpeechHang = 8;
            const buffered = _bargePreRoll;
            _bargePreRoll = [];
            for (let bi = 0; bi < buffered.length; bi++) _sendPcmFrame(buffered[bi]);
            return;
          }
          _bargeFrames = 0;
          _echoBaselineRms = 0;
          if (_bargePreRoll.length) _bargePreRoll = [];
          // Continuous low-pass 16kHz stream to Gemini Live + full native 48kHz continuous WAV for Shadow ASR!
          prismaLiveEngine.micLevel = rawRms < 0.002 ? 0 : Math.min(1, rawRms * 6.5);
          if (!Array.isArray(prismaLiveEngine._speechPreRoll)) prismaLiveEngine._speechPreRoll = [];
          if (!prismaLiveEngine._turnSpeechStarted) {
            if (rawRms >= 0.0022) {
              prismaLiveEngine._turnSpeechStarted = true;
              if (prismaLiveEngine._speechPreRoll.length) {
                for (let pi = 0; pi < prismaLiveEngine._speechPreRoll.length; pi++) {
                  _recordNativeShadowChunk(prismaLiveEngine._speechPreRoll[pi]);
                }
                prismaLiveEngine._speechPreRoll = [];
              }
              _recordNativeShadowChunk(inData);
            } else {
              prismaLiveEngine._speechPreRoll.push(new Float32Array(inData));
              if (prismaLiveEngine._speechPreRoll.length > 4) prismaLiveEngine._speechPreRoll.shift();
            }
          } else {
            // Once speech begins in this turn, record 100% continuously (zero mid-sentence pause splicing!)
            _recordNativeShadowChunk(inData);
          }
          const pcm16 = _downsampleTo16kInt16(inData, nativeCapRate);
          if (!pcm16.length) return;
          _sendPcmFrame(pcm16, rawRms < 0.0022);
        };
        const proc = await _createPrismaMicWorkletNode(capCtx, _onMicFloatFrame);
        if (mySeq !== prismaLiveEngine.sessionSeq || prismaLiveEngine.ws !== ws || !prismaVoice.open) {
          try { stream.getTracks().forEach(t => t.stop()); } catch (_) {}
          return;
        }
        prismaLiveEngine.procNode = proc;
        source.connect(proc);
        proc.connect(silentGain);
        silentGain.connect(capCtx.destination);
      } catch (micErr) {
        _setVoiceStatusText(lbl, `เชื่อมต่อ ${model} แล้ว (เปิดไมค์ไม่สำเร็จ: พิมพ์คุยด้านล่างได้)`, `Connected ${model} (mic unavailable — type below)`);
      }
    };

    ws.onmessage = async (ev) => {
      if (mySeq !== prismaLiveEngine.sessionSeq || prismaLiveEngine.ws !== ws || !prismaVoice.open) return;
      let raw = ev.data;
      if (raw instanceof Blob) raw = await raw.text();
      let msg = null;
      try { msg = JSON.parse(raw); } catch (_) { return; }
      if (!msg) return;
      if (msg.setupComplete) {
        prismaLiveEngine._reconnectAttempts = 0;
        prismaLiveEngine.setupComplete = true;
      }

      // v239: Capture Gemini Live sessionResumption handle for zero-loss reconnects
      if (msg.sessionResumptionUpdate && !prismaLiveEngine.incognito) {
        const sru = msg.sessionResumptionUpdate;
        if (sru.resumable && sru.newHandle) {
          if (!prismaLiveEngine.resumptionHandles) prismaLiveEngine.resumptionHandles = {};
          prismaLiveEngine.resumptionHandles[resumeKey] = String(sru.newHandle);
        }
      }
      // v239: Seamless auto-reconnect on server GoAway notice before forced disconnect
      if (msg.goAway) {
        _setVoiceStatusText(lbl, 'กำลังต่อสายอัตโนมัติพร้อมความจำเดิม...', 'Reconnecting seamlessly with context...');
        Promise.resolve(_flushVoiceTurnToSession(activeSid)).catch(() => {}).finally(() => {
          if (mySeq === prismaLiveEngine.sessionSeq && prismaVoice.open) {
            startNativeGeminiLive(effProf, { isAutoReconnect: true });
          }
        });
        return;
      }

      const sc = msg.serverContent;
      if (sc) {
        if (sc.interrupted && sess.barge_in !== false) {
          _stopLivePlaybackQueue();
          prismaLiveEngine.dropAudioUntilNextTurn = false;
          prismaLiveEngine.liveAssistantBubble = null;
          _setVoiceStatusText(lbl, 'กำลังฟังเสียงคุณ (Barge-in)...', 'Listening (Barge-in)...');
        }
        if (sc.inputTranscription && sc.inputTranscription.text) {
          prismaLiveEngine.dropAudioUntilNextTurn = false;
          _appendLiveTranscript('user', sc.inputTranscription.text, false);
        }
        if (sc.outputTranscription && sc.outputTranscription.text) {
          if (!prismaLiveEngine.dropAudioUntilNextTurn) {
            _appendLiveTranscript('assistant', sc.outputTranscription.text, false);
          }
        }
        if (sc.modelTurn && Array.isArray(sc.modelTurn.parts)) {
          sc.modelTurn.parts.forEach(part => {
            if (prismaLiveEngine.dropAudioUntilNextTurn) return;
            if (part.text) _appendLiveTranscript('assistant', part.text, false);
            if (part.inlineData && part.inlineData.mimeType && part.inlineData.mimeType.startsWith('audio/pcm') && part.inlineData.data) {
              prismaLiveEngine.liveUserBubble = null;
              prismaLiveEngine.isSpeaking = true;
              prismaVoice.mode = 'thinking';
              _setVoiceStatusText(lbl, `${model} กำลังพูดตอบ...`, `${model} speaking...`);
              _playLivePcm24k(part.inlineData.data, part.inlineData.mimeType);
            }
          });
        }
        if (sc.turnComplete) {
          prismaLiveEngine.dropAudioUntilNextTurn = false;
          const _rtcRem = Math.max(0, (prismaLiveEngine._serverRtcQueuedUntil || 0) - Date.now());
          const _stillPlaying = prismaLiveEngine.activeSources.length > 0 || _rtcRem > 0;
          if (!_stillPlaying) {
            prismaLiveEngine._turnAudioSink = '';
            prismaLiveEngine.isSpeaking = false;
          }
          prismaLiveEngine.liveAssistantBubble = null;
          prismaLiveEngine.liveUserBubble = null;
          _flushVoiceTurnToSession(activeSid);
          prismaVoice.mode = prismaVoice.micOn ? 'listening' : 'idle';
          _setVoiceStatusText(lbl, prismaVoice.micOn ? `${model} · กำลังฟัง...` : 'พักไมโครโฟนชั่วคราว', prismaVoice.micOn ? `${model} · Listening...` : 'Mic paused');
          setTimeout(_flushPendingVoiceNotices, Math.max(450, _rtcRem + 450));
        }
      }

      if (msg.toolCall && Array.isArray(msg.toolCall.functionCalls)) {
        const syncResponses = [];
        for (const fc of msg.toolCall.functionCalls) {
          if (fc.name === 'show_voice_app') {
            renderVoiceVisualApp(fc.args || {});
            syncResponses.push({
              id: fc.id,
              name: fc.name,
              response: { result: `Displayed ${(fc.args && fc.args.title) || 'App'} on Voice Visual Canvas.` },
            });
            continue;
          }
          if (fc.name === 'dispatch_voice_job' || fc.name === 'delegate_to_prisma') {
            _setVoiceStatusText(lbl, 'กำลังส่งงานขนานให้หลังบ้าน Prisma...', 'Dispatching background task...');
            try {
              const tr = await api('/api/voice/tool-exec', {
                method: 'POST',
                body: JSON.stringify({ tool: fc.name, args: fc.args || {}, profile: sess.profile_id, session_id: activeSid }),
              });
              syncResponses.push({ id: fc.id, name: fc.name, response: { result: tr.result || tr.error || 'dispatched' } });
              setTimeout(pollVoiceJobsOnce, 250);
            } catch (te) {
              syncResponses.push({ id: fc.id, name: fc.name, response: { error: te.message || 'dispatch error' } });
            }
            continue;
          }
          const _en = _isVoiceLocaleEn();
          const _vToolMap = _en
            ? { get_weather: '🌤️ Checking live weather...', web_search: '🔍 Searching the web...', web_fetch: '🌐 Reading webpage...', list_files: 'Listing files...', recall_voice_memory: 'Recalling memory...', ask_prisma_deep_think: 'Deep-thinking...' }
            : { get_weather: '🌤️ กำลังเช็กพยากรณ์อากาศสด...', web_search: '🔍 กำลังค้นหาข้อมูลบนอินเทอร์เน็ต...', web_fetch: '🌐 กำลังเปิดอ่านหน้าเว็บ...', list_files: 'กำลังดูรายการไฟล์...', recall_voice_memory: 'กำลังค้นความจำและประวัติเก่า...', ask_prisma_deep_think: 'กำลังวิเคราะห์เชิงลึกด้วยสมองหลัก...' };
          _setVoiceStatusText(lbl, _vToolMap[fc.name] || `⚙️ กำลังเรียกใช้ ${fc.name}...`, _vToolMap[fc.name] || `⚙️ Running ${fc.name}...`);
          try {
            const tr = await api('/api/voice/tool-exec', {
              method: 'POST',
              body: JSON.stringify({ tool: fc.name, args: fc.args || {}, profile: sess.profile_id, session_id: activeSid }),
            });
            if (tr && tr.ui_action === 'show_voice_app' && tr.args) {
              renderVoiceVisualApp(tr.args);
            } else if (tr && tr.ui_action === 'ui_command' && tr.ui_command && typeof handlePrismaUiCommand === 'function') {
              handlePrismaUiCommand(tr.ui_command);
            }
            syncResponses.push({ id: fc.id, name: fc.name, response: { result: tr.result || tr.error || 'ok' } });
          } catch (te) {
            syncResponses.push({ id: fc.id, name: fc.name, response: { error: te.message || 'tool error' } });
          }
        }
        if (syncResponses.length && ws.readyState === 1) {
          ws.send(JSON.stringify({ toolResponse: { functionResponses: syncResponses } }));
        }
      }
    };

    ws.onerror = () => {
      _setVoiceStatusText(lbl, `เกิดข้อผิดพลาดในการเชื่อมต่อ ${model}`, `Connection error on ${model}`);
    };
    ws.onclose = (ev) => {
      prismaLiveEngine.connected = false;
      // v239: Always flush any partial/pending voice transcript to SQLite on unexpected drop
      if (prismaLiveEngine.pendingUserText || prismaLiveEngine.pendingAssistantText) {
        Promise.resolve(_flushVoiceTurnToSession(activeSid)).catch(() => {});
      }
      if (mySeq !== prismaLiveEngine.sessionSeq || !prismaVoice.open) return;
      if (ev && ev.code && ev.code !== 1000) {
        const attempts = prismaLiveEngine._reconnectAttempts || 0;
        const is1007 = (ev.code === 1007);
        if (is1007 && prismaLiveEngine.resumptionHandles) {
          delete prismaLiveEngine.resumptionHandles[resumeKey];
        }
        const maxRetries = is1007 ? 1 : 2;
        const loopCnt = Number((sess && sess.loop_count) || (prismaLiveEngine._lastCreds && prismaLiveEngine._lastCreds.loop_count) || 1);
        const effMaxRetries = Math.max(maxRetries, Math.min(4, loopCnt - 1));
        if (attempts < effMaxRetries) {
          prismaLiveEngine._reconnectAttempts = attempts + 1;
          _setVoiceStatusText(
            lbl,
            is1007 ? `สายหลุด (1007) · กำลังลองต่อใหม่แบบโหมดปลอดภัย...` : `สายหลุด (${ev.code}) · กำลังต่อใหม่อัตโนมัติ (${attempts + 1}/${effMaxRetries})...`,
            is1007 ? `Disconnected (1007) · Retrying safe mode...` : `Disconnected (${ev.code}) · Auto-reconnecting (${attempts + 1}/${effMaxRetries})...`
          );
          if (pill) pill.textContent = _isVoiceLocaleEn()
            ? (is1007 ? 'Resetting Gemini Live connection...' : 'Auto-reconnecting with context...')
            : (is1007 ? 'กำลังรีเซ็ตการเชื่อมต่อ Gemini Live...' : 'กำลังต่อสายอัตโนมัติพร้อมความจำเดิม...');
          const lc = prismaLiveEngine._lastCreds || {};
          setTimeout(() => {
            if (mySeq === prismaLiveEngine.sessionSeq && prismaVoice.open) {
              startNativeGeminiLive(effProf, {
                isAutoReconnect: true,
                safeMinimalSetup: is1007,
                failedTrackerId: lc.tracker_id || '',
                failedModel: lc.model || '',
                failedReason: ev.reason || ('WS ' + ev.code),
              });
            }
          }, 900 * (attempts + 1));
        } else {
          const reasonTxt = String(ev.reason || '').trim();
          const isKeyErr = /api key not valid|invalid api key|unauthenticated/i.test(reasonTxt);
          const keyHintInfo = sess.key_name ? ` [คีย์: ${sess.key_name}${sess.key_hint ? ' · ' + sess.key_hint : ''}]` : '';
          const msgTxt = isKeyErr
            ? `API Key ของโมเดลเสียงสดไม่ถูกต้อง${keyHintInfo} — กรุณาตรวจสอบว่าคีย์ครบถ้วนไม่ขาดตัวอักษรหน้า (เช่น AQ.... หรือ AIza...)`
            : `สายหลุด (${ev.code}): ${reasonTxt || 'กรุณาลองเปิดโหมดเสียงใหม่อีกครั้ง'}`;
          if (lbl) lbl.textContent = msgTxt;
          if (pill) pill.textContent = reasonTxt ? `Closed (${ev.code}): ${reasonTxt.slice(0, 90)}` : `WebSocket Closed (${ev.code})`;
          toast(msgTxt, 'err');
          if (!isKeyErr && prismaVoice.micOn && typeof startHandsFreeListening === 'function') {
            startHandsFreeListening();
          }
        }
      }
    };
    return true;
  } catch (e) {
    toast(e.message || 'Failed to connect to Gemini Live', 'err');
    return false;
  }
}


;(function wireVoiceChatAutoHideScrollbar() {
  document.addEventListener('DOMContentLoaded', () => {
    const el = document.getElementById('voiceChatMsgs');
    if (!el || el.dataset.scrollWired) return;
    el.dataset.scrollWired = '1';
    let t = null;
    el.addEventListener('scroll', () => {
      el.classList.add('scrolling');
      if (t) clearTimeout(t);
      t = setTimeout(() => el.classList.remove('scrolling'), 900);
    }, { passive: true });
  });
})();
