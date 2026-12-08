import 'dart:convert';
import 'package:http/http.dart' as http;

/// Multi-Device JWT + Delta Sync client for Prisma `/api/v1/auth/device` & `/api/v1/sync`.
class PrismaSyncService {
  final String baseUrl;
  String? accessToken;
  String? refreshToken;
  int lastCursor = 0;

  PrismaSyncService({required this.baseUrl});

  Future<bool> registerDevice({
    required String deviceId,
    String deviceName = 'Flutter Mobile',
    String platform = 'flutter',
  }) async {
    final res = await http.post(
      Uri.parse('$baseUrl/api/v1/auth/device/token'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({
        'device_id': deviceId,
        'device_name': deviceName,
        'platform': platform,
      }),
    );
    if (res.statusCode == 200) {
      final data = jsonDecode(res.body) as Map<String, dynamic>;
      accessToken = data['access_token']?.toString();
      refreshToken = data['refresh_token']?.toString();
      return accessToken != null;
    }
    return false;
  }

  Future<List<Map<String, dynamic>>> pullDeltaEvents() async {
    final headers = <String, String>{'Accept': 'application/json'};
    if (accessToken != null) {
      headers['Authorization'] = 'Bearer $accessToken';
    }
    final res = await http.get(
      Uri.parse('$baseUrl/api/v1/sync?since=$lastCursor'),
      headers: headers,
    );
    if (res.statusCode != 200) return [];
    final data = jsonDecode(res.body) as Map<String, dynamic>;
    final events = (data['events'] as List<dynamic>? ?? [])
        .map((e) => Map<String, dynamic>.from(e as Map))
        .toList();
    final nextCursor = data['cursor'];
    if (nextCursor is int) {
      lastCursor = nextCursor;
    }
    return events;
  }
}
