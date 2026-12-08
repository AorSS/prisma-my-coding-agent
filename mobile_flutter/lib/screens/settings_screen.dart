import 'package:flutter/material.dart';
import '../models/prisma_models.dart';
import '../services/i18n_service.dart';
import '../services/prisma_api_client.dart';
import '../services/sync_service.dart';
import '../widgets/backup_panel.dart';
import '../widgets/language_switcher.dart';
import '../widgets/prisma_avatar.dart';
import '../widgets/prisma_badge.dart';
import '../widgets/prisma_card.dart';

class SettingsScreen extends StatefulWidget {
  final PrismaApiClient api;
  final PrismaConnectionConfig initialConfig;
  final ValueChanged<PrismaConnectionConfig> onSave;

  const SettingsScreen({
    super.key,
    required this.api,
    required this.initialConfig,
    required this.onSave,
  });

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  late final TextEditingController _urlCtrl;
  late final TextEditingController _keyCtrl;
  late final PrismaI18nService _i18n;
  late final PrismaSyncService _sync;
  bool _testing = false;
  String _statusText = '';
  bool _statusOk = false;

  @override
  void initState() {
    super.initState();
    _urlCtrl = TextEditingController(text: widget.initialConfig.baseUrl);
    _keyCtrl = TextEditingController(text: widget.initialConfig.apiKey);
    _i18n = PrismaI18nService(baseUrl: widget.initialConfig.baseUrl);
    _sync = PrismaSyncService(baseUrl: widget.initialConfig.baseUrl);
    _i18n.addListener(_onI18nChanged);
    _i18n.init();
  }

  void _onI18nChanged() {
    if (mounted) setState(() {});
  }

  @override
  void dispose() {
    _i18n.removeListener(_onI18nChanged);
    _urlCtrl.dispose();
    _keyCtrl.dispose();
    _i18n.dispose();
    super.dispose();
  }

  Future<void> _saveAndTest() async {
    final cfg = PrismaConnectionConfig(
      baseUrl: _urlCtrl.text.trim(),
      apiKey: _keyCtrl.text.trim(),
    );
    widget.onSave(cfg);
    setState(() {
      _testing = true;
      _statusText = _i18n.t('common.loading', fallback: 'กำลังทดสอบเชื่อมต่อ Core API...');
    });
    try {
      final health = await widget.api.checkHealth();
      await _sync.pullDeltaEvents();
      setState(() {
        _statusOk = true;
        _statusText =
            'Prisma ${health['version']} · @${health['active_profile']} (${_i18n.t('status.online', fallback: 'Online')})';
      });
    } catch (e) {
      setState(() {
        _statusOk = false;
        _statusText = '${_i18n.t('status.offline', fallback: 'Offline')}: $e';
      });
    } finally {
      if (mounted) setState(() => _testing = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Directionality(
      textDirection: _i18n.textDirection,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          PrismaCard(
            title: _i18n.t('settings.connect_title', fallback: 'เชื่อมต่อ Prisma Core API'),
            subtitle: 'Tailscale Serve / Tunnel URL · Multi-Device Delta Sync',
            trailing: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                const PrismaAvatar(emoji: '◈', size: 32),
                const SizedBox(width: 8),
                PrismaBadge(
                  label: _statusOk
                      ? _i18n.t('status.online', fallback: 'ONLINE')
                      : _i18n.t('status.ready', fallback: 'READY'),
                  tone: _statusOk ? PrismaBadgeTone.ok : PrismaBadgeTone.info,
                ),
              ],
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                TextField(
                  controller: _urlCtrl,
                  decoration: const InputDecoration(
                    labelText: 'Server Base URL',
                    hintText: 'https://bo-pc.tailbd126f.ts.net:8443',
                    border: OutlineInputBorder(),
                    prefixIcon: Icon(Icons.dns_rounded),
                  ),
                  keyboardType: TextInputType.url,
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: _keyCtrl,
                  obscureText: true,
                  decoration: const InputDecoration(
                    labelText: 'API Key (Bearer Token)',
                    hintText: 'pk_prisma_...',
                    border: OutlineInputBorder(),
                    prefixIcon: Icon(Icons.key_rounded),
                  ),
                ),
                const SizedBox(height: 14),
                FilledButton.icon(
                  onPressed: _testing ? null : _saveAndTest,
                  icon: _testing
                      ? const SizedBox(
                          width: 16,
                          height: 16,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Icon(Icons.check_circle_outline),
                  label: Text(_i18n.t('settings.connect_save_test', fallback: 'บันทึกและทดสอบเชื่อมต่อ')),
                ),
                if (_statusText.isNotEmpty) ...[
                  const SizedBox(height: 12),
                  Text(
                    _statusText,
                    style: TextStyle(
                      color: _statusOk ? Colors.greenAccent : Colors.redAccent,
                      fontSize: 13,
                    ),
                  ),
                ],
              ],
            ),
          ),
          const SizedBox(height: 12),
          PrismaCard(
            title: _i18n.t('settings.language', fallback: 'ภาษา (Language / i18n)'),
            subtitle: '10 Languages + RTL',
            child: PrismaLanguageSwitcher(
              i18nService: _i18n,
              onChanged: (_) => setState(() {}),
            ),
          ),
          const SizedBox(height: 12),
          PrismaBackupPanel(baseUrl: _urlCtrl.text.trim(), i18n: _i18n),
        ],
      ),
    );
  }
}
