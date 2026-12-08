import 'dart:async';
import 'dart:convert';
import 'package:http/http.dart' as http;
import '../models/prisma_models.dart';

class PrismaApiException implements Exception {
  final int statusCode;
  final String message;

  PrismaApiException(this.statusCode, this.message);

  @override
  String toString() => 'HTTP $statusCode: $message';
}

class PrismaApiClient {
  PrismaConnectionConfig config;
  final http.Client _http;

  PrismaApiClient({required this.config, http.Client? httpClient})
      : _http = httpClient ?? http.Client();

  Uri _uri(String path, [Map<String, String>? query]) {
    final base = config.normalizedBaseUrl;
    final cleanPath = path.startsWith('/') ? path : '/$path';
    final uri = Uri.parse('$base$cleanPath');
    if (query == null || query.isEmpty) return uri;
    return uri.replace(queryParameters: {...uri.queryParameters, ...query});
  }

  Map<String, String> _headers({bool jsonBody = false}) {
    final h = <String, String>{'Accept': 'application/json'};
    if (jsonBody) h['Content-Type'] = 'application/json; charset=utf-8';
    final key = config.apiKey.trim();
    if (key.isNotEmpty) {
      h['Authorization'] = 'Bearer $key';
      h['X-API-Key'] = key;
    }
    return h;
  }

  Map<String, dynamic> _decodeJson(http.Response res) {
    final body = utf8.decode(res.bodyBytes);
    final decoded = body.isEmpty ? <String, dynamic>{} : jsonDecode(body);
    final map = decoded is Map<String, dynamic>
        ? decoded
        : <String, dynamic>{'data': decoded};
    if (res.statusCode < 200 || res.statusCode >= 300) {
      throw PrismaApiException(
        res.statusCode,
        (map['error'] ?? map['message'] ?? body).toString(),
      );
    }
    return map;
  }

  Future<Map<String, dynamic>> checkHealth() async {
    final res = await _http
        .get(_uri('/api/v1/health'), headers: _headers())
        .timeout(const Duration(seconds: 8));
    return _decodeJson(res);
  }

  Future<Map<String, dynamic>> getState() async {
    final res = await _http
        .get(_uri('/api/v1/state'), headers: _headers())
        .timeout(const Duration(seconds: 15));
    return _decodeJson(res);
  }

  Future<Map<String, dynamic>> sendChat({
    required String message,
    String? role,
    String? sessionId,
    bool asyncRun = true,
  }) async {
    final res = await _http.post(
      _uri('/api/v1/chat'),
      headers: _headers(jsonBody: true),
      body: jsonEncode({
        'message': message,
        if (role != null && role.isNotEmpty) 'role': role,
        if (sessionId != null && sessionId.isNotEmpty) 'session_id': sessionId,
        'async': asyncRun,
      }),
    );
    return _decodeJson(res);
  }

  Future<List<PrismaSession>> listSessions({String? profileId}) async {
    final res = await _http.get(
      _uri(
        '/api/v1/sessions',
        profileId != null && profileId.isNotEmpty ? {'profile': profileId} : null,
      ),
      headers: _headers(),
    );
    final map = _decodeJson(res);
    final raw = map['sessions'];
    if (raw is! List) return const [];
    return raw
        .whereType<Map>()
        .map((e) => PrismaSession.fromJson(Map<String, dynamic>.from(e)))
        .toList();
  }

  Future<PrismaSession> createSession({
    required String title,
    String profileId = 'prisma',
  }) async {
    final res = await _http.post(
      _uri('/api/v1/sessions'),
      headers: _headers(jsonBody: true),
      body: jsonEncode({
        'title': title,
        'profile_id': profileId,
        'channel': 'web',
      }),
    );
    final map = _decodeJson(res);
    return PrismaSession.fromJson(
      Map<String, dynamic>.from((map['session'] as Map?) ?? const {}),
    );
  }

  Future<void> resumeSession(String sessionId) async {
    final res = await _http.post(
      _uri('/api/v1/sessions/${Uri.encodeComponent(sessionId)}/resume'),
      headers: _headers(jsonBody: true),
      body: '{}',
    );
    _decodeJson(res);
  }

  Future<void> saveVoiceTurn({
    required String sessionId,
    required String userText,
    required String assistantText,
    String profileId = 'prisma',
  }) async {
    final res = await _http.post(
      _uri('/api/v1/sessions/${Uri.encodeComponent(sessionId)}/voice-turn'),
      headers: _headers(jsonBody: true),
      body: jsonEncode({
        'user_text': userText,
        'assistant_text': assistantText,
        'profile_id': profileId,
      }),
    );
    _decodeJson(res);
  }

  Future<List<PrismaProfile>> listProfiles() async {
    final res = await _http.get(_uri('/api/v1/profiles'), headers: _headers());
    final map = _decodeJson(res);
    final raw = map['profiles'];
    if (raw is! List) return const [];
    return raw
        .whereType<Map>()
        .map((e) => PrismaProfile.fromJson(Map<String, dynamic>.from(e)))
        .toList();
  }

  Future<void> activateProfile(String profileId) async {
    final res = await _http.post(
      _uri('/api/v1/profiles/${Uri.encodeComponent(profileId)}/activate'),
      headers: _headers(jsonBody: true),
      body: '{}',
    );
    _decodeJson(res);
  }

  Future<void> approveExecution({
    required bool approved,
    bool allowAlways = false,
  }) async {
    final res = await _http.post(
      _uri('/api/v1/execution/approve'),
      headers: _headers(jsonBody: true),
      body: jsonEncode({
        'approved': approved,
        'allow_always': allowAlways,
      }),
    );
    _decodeJson(res);
  }

  Future<void> stopExecution() async {
    final res = await _http.post(
      _uri('/api/v1/execution/stop'),
      headers: _headers(jsonBody: true),
      body: '{}',
    );
    _decodeJson(res);
  }

  Future<Map<String, dynamic>> createVoiceSession({
    required String profileId,
    String? sessionId,
  }) async {
    final res = await _http.post(
      _uri('/api/v1/profiles/${Uri.encodeComponent(profileId)}/voice-session'),
      headers: _headers(jsonBody: true),
      body: jsonEncode({
        if (sessionId != null && sessionId.isNotEmpty) 'session_id': sessionId,
      }),
    );
    return _decodeJson(res);
  }

  Future<Map<String, dynamic>> executeVoiceTool({
    required String tool,
    required Map<String, dynamic> args,
    required String profile,
    String? sessionId,
  }) async {
    final res = await _http.post(
      _uri('/api/v1/voice/tool-exec'),
      headers: _headers(jsonBody: true),
      body: jsonEncode({
        'tool': tool,
        'args': args,
        'profile': profile,
        if (sessionId != null && sessionId.isNotEmpty) 'session_id': sessionId,
      }),
    );
    return _decodeJson(res);
  }

  Future<List<PrismaVoiceJob>> listVoiceJobs() async {
    final res = await _http.get(_uri('/api/v1/voice/jobs'), headers: _headers());
    final map = _decodeJson(res);
    final raw = map['jobs'];
    if (raw is! List) return const [];
    return raw
        .whereType<Map>()
        .map((e) => PrismaVoiceJob.fromJson(Map<String, dynamic>.from(e)))
        .toList();
  }

  Future<void> approveVoiceJob({
    required String jobId,
    required bool approved,
    bool allowAlways = false,
  }) async {
    final res = await _http.post(
      _uri('/api/v1/voice/jobs/approve'),
      headers: _headers(jsonBody: true),
      body: jsonEncode({
        'job_id': jobId,
        'approved': approved,
        'allow_always': allowAlways,
      }),
    );
    _decodeJson(res);
  }

  /// Subscribe to Unified SSE Stream (`/api/v1/events/stream`).
  Stream<PrismaEvent> subscribeEvents({String? sessionId}) async* {
    final query = <String, String>{};
    if (sessionId != null && sessionId.isNotEmpty) {
      query['session_id'] = sessionId;
    }
    if (config.apiKey.trim().isNotEmpty) {
      query['api_key'] = config.apiKey.trim();
    }
    final req = http.Request('GET', _uri('/api/v1/events/stream', query));
    req.headers.addAll(_headers());
    req.headers['Accept'] = 'text/event-stream';

    final streamed = await _http.send(req);
    if (streamed.statusCode < 200 || streamed.statusCode >= 300) {
      throw PrismaApiException(streamed.statusCode, 'SSE connection failed');
    }

    final dataBuf = StringBuffer();
    await for (final line
        in streamed.stream.transform(utf8.decoder).transform(const LineSplitter())) {
      if (line.isEmpty) {
        if (dataBuf.isNotEmpty) {
          final rawJson = dataBuf.toString().trim();
          dataBuf.clear();
          try {
            final parsed = jsonDecode(rawJson);
            if (parsed is Map<String, dynamic>) {
              yield PrismaEvent.fromJson(parsed);
            }
          } catch (_) {}
        }
      } else if (line.startsWith('data:')) {
        dataBuf.writeln(line.substring(5).trimLeft());
      }
    }
  }
}
