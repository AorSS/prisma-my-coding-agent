import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import '../services/i18n_service.dart';
import 'prisma_badge.dart';
import 'prisma_card.dart';

class PrismaBackupPanel extends StatefulWidget {
  final String baseUrl;
  final PrismaI18nService? i18n;
  const PrismaBackupPanel({super.key, required this.baseUrl, this.i18n});

  @override
  State<PrismaBackupPanel> createState() => _PrismaBackupPanelState();
}

class _PrismaBackupPanelState extends State<PrismaBackupPanel> {
  List<Map<String, dynamic>> _backups = [];
  bool _loading = false;

  @override
  void initState() {
    super.initState();
    _loadBackups();
  }

  String _t(String key, String fallback) => widget.i18n?.t(key, fallback: fallback) ?? fallback;

  Future<void> _loadBackups() async {
    setState(() => _loading = true);
    try {
      final res = await http.get(Uri.parse('${widget.baseUrl}/api/ops/backups'));
      if (res.statusCode == 200) {
        final data = jsonDecode(res.body) as Map<String, dynamic>;
        final items = (data['backups'] as List<dynamic>? ?? [])
            .map((e) => Map<String, dynamic>.from(e as Map))
            .toList();
        setState(() => _backups = items);
      }
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _createBackup() async {
    setState(() => _loading = true);
    try {
      await http.post(
        Uri.parse('${widget.baseUrl}/api/ops/backups'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({'label': 'flutter-mobile'}),
      );
      await _loadBackups();
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return PrismaCard(
      title: _t('backup.title', 'Online Hot Backup'),
      subtitle: _t('backup.subtitle', 'SQLite snapshot & SHA-256 verification'),
      trailing: ElevatedButton(
        onPressed: _loading ? null : _createBackup,
        child: Text('+ ${_t('backup.create_now', 'Backup')}'),
      ),
      child: _backups.isEmpty
          ? Text(_t('backup.empty_title', 'No backups yet'))
          : Column(
              children: _backups
                  .map(
                    (b) => ListTile(
                      dense: true,
                      contentPadding: EdgeInsets.zero,
                      title: Text((b['filename'] ?? b['backup_id'] ?? '').toString()),
                      subtitle: Text((b['created_at'] ?? '').toString()),
                      trailing: const PrismaBadge(label: 'SHA-256', tone: PrismaBadgeTone.ok),
                    ),
                  )
                  .toList(),
            ),
    );
  }
}
