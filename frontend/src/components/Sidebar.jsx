import React from 'react';
import { MessageSquare, Plus } from 'lucide-react';

export default function Sidebar({ sessions = [], activeSessionId, onSelectSession, onNewSession }) {
  return (
    <aside className="w-64 border-r border-zinc-800 bg-zinc-950/70 flex flex-col">
      <div className="p-3 border-b border-zinc-800">
        <button
          onClick={onNewSession}
          className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition"
        >
          <Plus className="w-4 h-4" />
          <span>New Chat</span>
        </button>
      </div>
      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {sessions.map((s) => (
          <button
            key={s.id}
            onClick={() => onSelectSession(s.id)}
            className={`w-full text-left px-3 py-2 rounded-xl text-sm flex items-center gap-2 transition ${
              s.id === activeSessionId
                ? 'bg-indigo-500/15 text-indigo-300 border border-indigo-500/30'
                : 'text-zinc-400 hover:bg-zinc-900 hover:text-zinc-200'
            }`}
          >
            <MessageSquare className="w-4 h-4 shrink-0" />
            <span className="truncate">{s.title || s.id}</span>
          </button>
        ))}
      </div>
    </aside>
  );
}
