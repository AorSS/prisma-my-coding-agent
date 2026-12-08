export interface PrismaMessage {
  role: 'user' | 'assistant' | 'system';
  content: string;
  ts?: string;
  profile_id?: string;
}

export interface PrismaSession {
  id: string;
  title: string;
  profile_id: string;
  pinned?: boolean;
  updated_at?: string;
}

export interface PrismaState {
  server_version: string;
  active_profile: string;
  active_session: string | null;
  model: string;
  sessions: PrismaSession[];
  messages: PrismaMessage[];
}

export interface AuthStatus {
  ok: boolean;
  auth_enabled: boolean;
  authenticated: boolean;
  user: string | null;
  csrf_token: string;
}
