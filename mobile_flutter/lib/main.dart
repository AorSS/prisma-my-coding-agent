import 'dart:async';
import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'models/prisma_models.dart';
import 'screens/chat_screen.dart';
import 'screens/settings_screen.dart';
import 'screens/voice_screen.dart';
import 'services/prisma_api_client.dart';

void main() {
  runApp(const PrismaMobileApp());
}

class PrismaMobileApp extends StatelessWidget {
  const PrismaMobileApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Prisma Mobile',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        brightness: Brightness.dark,
        useMaterial3: true,
        scaffoldBackgroundColor: const Color(0xFF0B0F17),
        colorScheme: const ColorScheme.dark(
          primary: Color(0xFF3B82F6),
          secondary: Color(0xFF38BDF8),
          surface: Color(0xFF121826),
        ),
      ),
      home: const PrismaHomeShell(),
    );
  }
}

class PrismaHomeShell extends StatefulWidget {
  const PrismaHomeShell({super.key});

  @override
  State<PrismaHomeShell> createState() => _PrismaHomeShellState();
}

class _PrismaHomeShellState extends State<PrismaHomeShell> {
  int _tabIndex = 0;
  PrismaConnectionConfig _config = const PrismaConnectionConfig();
  late final PrismaApiClient _api;
  StreamSubscription<PrismaEvent>? _sseSub;
  PrismaEvent? _latestEvent;
  bool _loaded = false;

  @override
  void initState() {
    super.initState();
    _api = PrismaApiClient(config: _config);
    _loadPrefsAndConnect();
  }

  @override
  void dispose() {
    _sseSub?.cancel();
    super.dispose();
  }

  Future<void> _loadPrefsAndConnect() async {
    final prefs = await SharedPreferences.getInstance();
    final url = prefs.getString('prisma_base_url') ?? 'http://127.0.0.1:8765';
    final key = prefs.getString('prisma_api_key') ?? '';
    final cfg = PrismaConnectionConfig(baseUrl: url, apiKey: key);
    if (!mounted) return;
    setState(() {
      _config = cfg;
      _api.config = cfg;
      _loaded = true;
    });
    _startSse();
  }

  void _startSse() {
    _sseSub?.cancel();
    _sseSub = _api.subscribeEvents().listen(
      (ev) {
        if (!mounted) return;
        setState(() => _latestEvent = ev);
      },
      onError: (_) {
        Future.delayed(const Duration(seconds: 4), () {
          if (mounted) _startSse();
        });
      },
    );
  }

  Future<void> _saveConfig(PrismaConnectionConfig cfg) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('prisma_base_url', cfg.baseUrl);
    await prefs.setString('prisma_api_key', cfg.apiKey);
    if (!mounted) return;
    setState(() {
      _config = cfg;
      _api.config = cfg;
    });
    _startSse();
  }

  @override
  Widget build(BuildContext context) {
    if (!_loaded) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }
    return Scaffold(
      appBar: AppBar(
        title: const Text('◈ Prisma Mobile'),
        backgroundColor: const Color(0xFF0B0F17),
        elevation: 0,
      ),
      body: IndexedStack(
        index: _tabIndex,
        children: [
          ChatScreen(api: _api, latestEvent: _latestEvent),
          VoiceScreen(api: _api, latestEvent: _latestEvent),
          SettingsScreen(
            api: _api,
            initialConfig: _config,
            onSave: _saveConfig,
          ),
        ],
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _tabIndex,
        onDestinationSelected: (i) => setState(() => _tabIndex = i),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.chat_bubble_outline), label: 'Chat'),
          NavigationDestination(icon: Icon(Icons.mic_none_rounded), label: 'Voice'),
          NavigationDestination(icon: Icon(Icons.settings_outlined), label: 'Settings'),
        ],
      ),
    );
  }
}
