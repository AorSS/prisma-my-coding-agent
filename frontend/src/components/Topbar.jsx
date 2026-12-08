import React from 'react';
import { Sparkles, Settings, PanelLeft, RefreshCw } from 'lucide-react';

export default function Topbar({ state, onToggleSidebar, onOpenSettings, onRefresh }) {
  return (
    <header className="h-14 border-b border-zinc-800 bg-zinc-950/90 px-4 flex items-center justify-between">
      <div className="flex items-center gap-3">
        <button
          onClick={onToggleSidebar}
          className="p-2 rounded-lg hover:bg-zinc-800 text-zinc-300"
          title="Toggle Sidebar"
        >
          <PanelLeft className="w-4 h-4" />
        </button>
        <div className="flex items-center gap-2 font-semibold text-zinc-100">
          <Sparkles className="w-4 h-4 text-indigo-400" />
          <span>Prisma</span>
          <span className="text-xs px-2 py-0.5 rounded-full bg-indigo-500/15 text-indigo-300">
            {state?.server_version || 'v200'}
          </span>
        </div>
      </div>

      <div className="flex items-center gap-2">
        <span className="hidden sm:inline-block text-xs px-2.5 py-1 rounded-lg bg-zinc-900 border border-zinc-800 text-zinc-400">
          @{state?.active_profile || 'prisma'} · {state?.model || 'default'}
        </span>
        <button
          onClick={onRefresh}
          className="p-2 rounded-lg hover:bg-zinc-800 text-zinc-300"
          title="Refresh State"
        >
          <RefreshCw className="w-4 h-4" />
        </button>
        <button
          onClick={onOpenSettings}
          className="p-2 rounded-lg hover:bg-zinc-800 text-zinc-300"
          title="Settings"
        >
          <Settings className="w-4 h-4" />
        </button>
      </div>
    </header>
  );
}
