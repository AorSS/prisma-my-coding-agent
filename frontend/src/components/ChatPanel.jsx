import React, { useState } from 'react';
import { Send } from 'lucide-react';

export default function ChatPanel({ messages = [], onSend, busy = false }) {
  const [text, setText] = useState('');

  const handleSubmit = (e) => {
    e.preventDefault();
    const trimmed = text.trim();
    if (!trimmed || busy) return;
    setText('');
    onSend(trimmed);
  };

  return (
    <div className="flex-1 flex flex-col min-w-0 bg-zinc-950">
      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {messages.length === 0 ? (
          <div className="h-full flex items-center justify-center text-sm text-zinc-500">
            Start a conversation with Prisma...
          </div>
        ) : (
          messages.map((m, idx) => (
            <div
              key={idx}
              className={`max-w-2xl rounded-2xl px-4 py-3 text-sm whitespace-pre-wrap ${
                m.role === 'user'
                  ? 'ml-auto bg-indigo-600/20 border border-indigo-500/30 text-zinc-100'
                  : 'mr-auto bg-zinc-900 border border-zinc-800 text-zinc-200'
              }`}
            >
              <div className="text-[11px] font-medium text-zinc-400 mb-1">
                {m.role === 'user' ? 'You' : `@${m.profile_id || 'prisma'}`}
              </div>
              {m.content}
            </div>
          ))
        )}
      </div>

      <form onSubmit={handleSubmit} className="p-3 border-t border-zinc-800 bg-zinc-950">
        <div className="max-w-3xl mx-auto flex items-center gap-2 rounded-2xl border border-zinc-800 bg-zinc-900 px-3 py-2">
          <input
            type="text"
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Message Prisma..."
            className="flex-1 bg-transparent text-sm text-zinc-100 placeholder-zinc-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={busy || !text.trim()}
            className="p-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 text-white transition"
          >
            <Send className="w-4 h-4" />
          </button>
        </div>
      </form>
    </div>
  );
}
