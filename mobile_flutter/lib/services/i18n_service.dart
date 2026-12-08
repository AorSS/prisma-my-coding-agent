import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;

/// Multi-language catalog service backed by Prisma `/api/v1/i18n/{locale}`.
/// Supports 10 built-in world languages (th, en, ja, zh, ko, es, fr, de, vi, ar) + automatic RTL TextDirection.
class PrismaI18nService extends ChangeNotifier {
  static const Set<String> rtlLocales = {'ar', 'he', 'fa', 'ur'};

  final String baseUrl;
  String _currentLocale = 'th';
  Map<String, String> _messages = {};
  List<Map<String, String>> _availableLocales = [
    {'code': 'th', 'name': 'ไทย (Thai)', 'dir': 'ltr'},
    {'code': 'en', 'name': 'English', 'dir': 'ltr'},
    {'code': 'ja', 'name': '日本語 (Japanese)', 'dir': 'ltr'},
    {'code': 'zh', 'name': '中文 (Chinese)', 'dir': 'ltr'},
    {'code': 'ko', 'name': '한국어 (Korean)', 'dir': 'ltr'},
    {'code': 'es', 'name': 'Español (Spanish)', 'dir': 'ltr'},
    {'code': 'fr', 'name': 'Français (French)', 'dir': 'ltr'},
    {'code': 'de', 'name': 'Deutsch (German)', 'dir': 'ltr'},
    {'code': 'vi', 'name': 'Tiếng Việt (Vietnamese)', 'dir': 'ltr'},
    {'code': 'ar', 'name': 'العربية (Arabic)', 'dir': 'rtl'},
  ];

  PrismaI18nService({required this.baseUrl});

  String get currentLocale => _currentLocale;
  List<Map<String, String>> get availableLocales => _availableLocales;
  bool get isRtl =>
      _messages['meta.dir'] == 'rtl' || rtlLocales.contains(_currentLocale.split('-').first);
  TextDirection get textDirection => isRtl ? TextDirection.rtl : TextDirection.ltr;

  Future<void> init({String defaultLocale = 'th'}) async {
    try {
      final res = await http.get(Uri.parse('$baseUrl/api/v1/i18n/locales'));
      if (res.statusCode == 200) {
        final data = jsonDecode(res.body) as Map<String, dynamic>;
        final raw = data['locales'] as List<dynamic>? ?? [];
        if (raw.isNotEmpty) {
          _availableLocales = raw
              .map((e) => {
                    'code': (e['code'] ?? 'th').toString(),
                    'name': (e['name'] ?? e['code'] ?? 'th').toString(),
                    'dir': (e['dir'] ?? 'ltr').toString(),
                  })
              .toList();
        }
      }
    } catch (_) {}
    await setLocale(defaultLocale);
  }

  Future<void> setLocale(String locale) async {
    _currentLocale = locale;
    try {
      final res = await http.get(Uri.parse('$baseUrl/api/v1/i18n/$locale'));
      if (res.statusCode == 200) {
        final data = jsonDecode(res.body) as Map<String, dynamic>;
        final msgs = (data['messages'] ?? data['bundle'] ?? {}) as Map<String, dynamic>;
        _messages = msgs.map((k, v) => MapEntry(k, v.toString()));
      }
    } catch (_) {}
    notifyListeners();
  }

  String t(String key, {Map<String, Object>? params, String? fallback}) {
    var text = _messages[key] ?? fallback ?? key;
    if (params != null) {
      params.forEach((k, v) {
        text = text.replaceAll('{$k}', v.toString());
      });
    }
    return text;
  }
}
