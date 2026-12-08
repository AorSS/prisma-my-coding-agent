/* Modular part 3 extracted from engine/stage-3d-engine.js */
function _collectCurrent3DScenePayload() {
  const srvM = (lastStateCache && lastStateCache.stage && lastStateCache.stage.model3d) || {};
  return {
    title: (document.getElementById('model3dTitle') && document.getElementById('model3dTitle').textContent) || srvM.title || 'Prisma 3D Scene',
    session_id: (lastStateCache && lastStateCache.session_id) || srvM.session_id || '',
    preset: (typeof prismaModel3D !== 'undefined' && prismaModel3D.preset) || srvM.preset || 'custom',
    style: (typeof prismaModel3D !== 'undefined' && prismaModel3D.style) || srvM.style || 'shaded',
    color: (typeof prismaModel3D !== 'undefined' && prismaModel3D.color) || srvM.color || '#38bdf8',
    objects: (typeof prismaModel3D !== 'undefined' && Array.isArray(prismaModel3D.objects) && prismaModel3D.objects.length) ? prismaModel3D.objects : (srvM.objects || []),
    vertices: (typeof prismaModel3D !== 'undefined' && Array.isArray(prismaModel3D.customVerts)) ? prismaModel3D.customVerts : (srvM.vertices || []),
    edges: (typeof prismaModel3D !== 'undefined' && Array.isArray(prismaModel3D.customEdges)) ? prismaModel3D.customEdges : (srvM.edges || []),
    notes: (document.getElementById('model3dNotes') && document.getElementById('model3dNotes').textContent) || srvM.notes || '',
    exported_at: new Date().toISOString(),
  };
}
function exportStage3DScene() {
  try {
    const payload = _collectCurrent3DScenePayload();
    const safeName = String(payload.title || 'prisma_3d').replace(/[^a-zA-Z0-9_-]+/g, '_').replace(/^_|_$/g, '') || 'prisma_3d';
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = safeName + '.prisma3d.json';
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    toast('Downloaded 3D Scene (' + a.download + ')', 'ok');
  } catch (e) { toast('3D Export failed: ' + e.message, 'err'); }
}
async function saveStage3DToWorkspace() {
  try {
    const payload = _collectCurrent3DScenePayload();
    const r = await api('/api/stage/3d/export', { method: 'POST', body: JSON.stringify({ session_id: payload.session_id, model3d: payload }) });
    toast('Saved 3D scene to workspace: ' + (r.saved_path || 'workspace_3d_scenes/'), 'ok');
  } catch (e) { toast(e.message, 'err'); }
}
async function importStage3DScene(files) {
  if (!files || !files.length) return;
  try {
    const txt = await files[0].text();
    const parsed = JSON.parse(txt);
    const sid = (lastStateCache && lastStateCache.session_id) || '';
    const r = await api('/api/stage/3d/import', { method: 'POST', body: JSON.stringify({ session_id: sid, scene: parsed }) });
    if (r.stage && typeof syncStageFromServer === 'function') {
      lastSyncedStageVersion = -1;
      syncStageFromServer(r.stage);
    }
    toast('Imported 3D scene (' + (parsed.title || files[0].name) + ')', 'ok');
  } catch (e) { toast('3D Import failed: ' + e.message, 'err'); }
}

let _smInitialized = false;
