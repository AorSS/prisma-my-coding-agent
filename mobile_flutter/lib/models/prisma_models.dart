class PrismaConnectionConfig {
  final String baseUrl;
  final String apiKey;

  const PrismaConnectionConfig({
    this.baseUrl = 'http://127.0.0.1:8765',
    this.apiKey = '',
  });

  String get normalizedBaseUrl {
    var u = baseUrl.trim();
    while (u.endsWith('/')) {
      u = u.substring(0, u.length - 1);
    }
    return u;
  }

  bool get isConfigured => normalizedBaseUrl.isNotEmpty;
}

class PrismaMessage {
  final String role;
  final String content;
  final String channel;

  const PrismaMessage({
    required this.role,
    required this.content,
    this.channel = 'web',
  });

  factory PrismaMessage.fromJson(Map<String, dynamic> json) {
    final rawContent = json['content'];
    return PrismaMessage(
      role: (json['role'] ?? 'assistant').toString(),
      content: rawContent is String ? rawContent : (rawContent?.toString() ?? ''),
      channel: (json['channel'] ?? 'web').toString(),
    );
  }
}

class PrismaSession {
  final String id;
  final String title;
  final String profileId;
  final String channel;
  final bool pinned;

  const PrismaSession({
    required this.id,
    required this.title,
    this.profileId = 'prisma',
    this.channel = 'web',
    this.pinned = false,
  });

  factory PrismaSession.fromJson(Map<String, dynamic> json) {
    return PrismaSession(
      id: (json['id'] ?? '').toString(),
      title: (json['title'] ?? 'New Session').toString(),
      profileId: (json['profile_id'] ?? 'prisma').toString(),
      channel: (json['channel'] ?? 'web').toString(),
      pinned: json['pinned'] == true,
    );
  }
}

class PrismaProfile {
  final String id;
  final String name;
  final String emoji;

  const PrismaProfile({
    required this.id,
    required this.name,
    this.emoji = '◈',
  });

  factory PrismaProfile.fromJson(Map<String, dynamic> json) {
    final av = json['avatar'];
    final emoji = av is Map ? (av['emoji'] ?? '◈').toString() : '◈';
    final id = (json['id'] ?? json['name'] ?? 'prisma').toString();
    return PrismaProfile(
      id: id,
      name: (json['name'] ?? id).toString(),
      emoji: emoji.isEmpty ? '◈' : emoji,
    );
  }
}

class PrismaVoiceJob {
  final String jobId;
  final String title;
  final String task;
  final String status;
  final String result;
  final String error;
  final String sessionId;
  final Map<String, dynamic>? pendingApproval;

  const PrismaVoiceJob({
    required this.jobId,
    required this.title,
    required this.task,
    required this.status,
    this.result = '',
    this.error = '',
    this.sessionId = '',
    this.pendingApproval,
  });

  factory PrismaVoiceJob.fromJson(Map<String, dynamic> json) {
    return PrismaVoiceJob(
      jobId: (json['job_id'] ?? json['id'] ?? '').toString(),
      title: (json['title'] ?? 'Background Task').toString(),
      task: (json['task'] ?? '').toString(),
      status: (json['status'] ?? 'running').toString(),
      result: (json['result'] ?? json['reply'] ?? '').toString(),
      error: (json['error'] ?? '').toString(),
      sessionId: (json['session_id'] ?? '').toString(),
      pendingApproval: json['pending_approval'] is Map
          ? Map<String, dynamic>.from(json['pending_approval'] as Map)
          : null,
    );
  }
}

class PrismaEvent {
  final String eventType;
  final String sessionId;
  final String activeProfile;
  final Map<String, dynamic> execution;
  final List<PrismaVoiceJob> voiceJobs;
  final List<Map<String, dynamic>> pendingApprovals;

  const PrismaEvent({
    required this.eventType,
    required this.sessionId,
    required this.activeProfile,
    required this.execution,
    required this.voiceJobs,
    required this.pendingApprovals,
  });

  factory PrismaEvent.fromJson(Map<String, dynamic> json) {
    final rawJobs = json['voice_jobs'];
    final rawApprovals = json['pending_approvals'];
    return PrismaEvent(
      eventType: (json['event_type'] ?? 'snapshot').toString(),
      sessionId: (json['session_id'] ?? '').toString(),
      activeProfile: (json['active_profile'] ?? 'prisma').toString(),
      execution: json['execution'] is Map
          ? Map<String, dynamic>.from(json['execution'] as Map)
          : const {},
      voiceJobs: rawJobs is List
          ? rawJobs
              .whereType<Map>()
              .map((e) => PrismaVoiceJob.fromJson(Map<String, dynamic>.from(e)))
              .toList()
          : const [],
      pendingApprovals: rawApprovals is List
          ? rawApprovals
              .whereType<Map>()
              .map((e) => Map<String, dynamic>.from(e))
              .toList()
          : const [],
    );
  }
}
