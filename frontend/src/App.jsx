import React, { useEffect, useState } from 'react';
import { prismaApi } from './api/prismaApi';
import Topbar from './components/Topbar';
import Sidebar from './components/Sidebar';
import ChatPanel from './components/ChatPanel';
import SettingsPanel from './components/SettingsPanel';

export default function App() {
  const [state, setState] = useState(null);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [busy, setBusy] = useState(false);

  const refreshState = async () => {
    try {
      const data = await prismaApi.getState();
      setState(data);
    } catch {
      // ignore offline preview errors
    }
  };

  useEffect(() => {
    refreshState();
  }, []);

  const handleSend = async (msg) => {
    setBusy(true);
    try {
      await prismaApi.sendChat(msg, state?.active_session);
      await refreshState();
    } finally {
      setBusy(false);
    }
  };

  const handleNewSession = async () => {
    await prismaApi.createSession('New Chat');
    await refreshState();
  };

  return (
    <div className="h-screen flex flex-col bg-zinc-950 text-zinc-100">
      <Topbar
        state={state}
        onToggleSidebar={() => setSidebarOpen((v) => !v)}
        onOpenSettings={() => setSettingsOpen(true)}
        onRefresh={refreshState}
      />
      <div className="flex-1 flex min-h-0">
        {sidebarOpen && (
          <Sidebar
            sessions={state?.sessions || []}
            activeSessionId={state?.active_session}
            onSelectSession={() => refreshState()}
            onNewSession={handleNewSession}
          />
        )}
        <ChatPanel messages={state?.messages || []} onSend={handleSend} busy={busy} />
      </div>
      <SettingsPanel open={settingsOpen} state={state} onClose={() => setSettingsOpen(false)} />
    </div>
  );
}
