import 'dart:async';
import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:web_socket_channel/web_socket_channel.dart';
import '../models/prisma_models.dart';
import '../services/prisma_api_client.dart';

class VoiceScreen extends StatefulWidget {
  final PrismaApiClient api;
  final PrismaEvent? latestEvent;

  const VoiceScreen({
    super.key,
    required this.api,
    this.latestEvent,
  });

  @override
  State<VoiceScreen> createState() => _VoiceScreenState();
}

class _VoiceScreenState extends State<VoiceScreen> {
  final _textCtrl = TextEditingController();
  WebSocketChannel? _ws;
  StreamSubscription? _wsSub;

  bool _connected = false;
  bool _connecting = false;
  String _status = 'พร้อมเชื่อมต่อ Gemini Live Voice Commander';
  String _activeProfile = 'prisma';
  String _activeSessionId = '';
  String _pendingUser = '';
  String _pendingAssistant = '';
  final List<PrismaMessage> _transcript = [];

  @override
  void dispose() {
    _disconnect();
    _textCtrl.dispose();
    super.dispose();
  }

  Future<void> _connect() async {
    if (_connecting || _connected) return;
    setState(() {
      _connecting = true;
      _status = 'กำลังขอสิทธิ์ Voice Session & ประวัติห้อง...';
    });
    try {
      final st = await widget.api.getState();
      _activeProfile = (st['active_profile'] ?? 'prisma').toString();
      _activeSessionId = (st['session_id'] ?? '').toString();

      final rawMsgs = (st['messages'] as List?) ?? const [];
      _transcript
        ..clear()
        ..addAll(rawMsgs
            .whereType<Map>()
            .map((e) => PrismaMessage.fromJson(Map<String, dynamic>.from(e)))
            .where((m) => m.content.trim().isNotEmpty));

      final sess = await widget.api.createVoiceSession(
        profileId: _activeProfile,
        sessionId: _activeSessionId,
      );
      final wsBase = (sess['ws_url'] ?? '').toString();
      final apiKey = (sess['api_key'] ?? '').toString();
      final model = (sess['model'] ?? 'gemini-3.8-live').toString();
      if (wsBase.isEmpty || apiKey.isEmpty) {
        throw Exception('ยังไม่ได้ตั้งค่า Gemini Live API Key ในโปรไฟล์ @$_activeProfile');
      }

      final ws = WebSocketChannel.connect(
        Uri.parse('$wsBase?key=${Uri.encodeQueryComponent(apiKey)}'),
      );
      _ws = ws;
      await ws.ready;

      final setupCfg = <String, dynamic>{
        'model': 'models/$model',
        'generationConfig': {
          'responseModalities': ['TEXT'],
        },
        'inputAudioTranscription': {},
        'systemInstruction': {
          'parts': [
            {'text': (sess['system_instruction'] ?? 'You are Prisma.').toString()}
          ]
        },
      };
      final tools = sess['tools'];
      if (tools is List && tools.isNotEmpty) {
        setupCfg['tools'] = tools;
      }
      ws.sink.add(jsonEncode({'setup': setupCfg}));

      _wsSub = ws.stream.listen(
        _onWsMessage,
        onError: (err) {
          if (mounted) {
            setState(() {
              _connected = false;
              _status = 'WebSocket error: $err';
            });
          }
        },
        onDone: () {
          if (mounted) {
            setState(() {
              _connected = false;
              _status = 'วางสายแล้ว';
            });
          }
        },
      );

      if (!mounted) return;
      setState(() {
        _connected = true;
        _connecting = false;
        _status = 'เชื่อมต่อ $model สำเร็จ (ห้อง $_activeSessionId)';
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _connecting = false;
        _connected = false;
        _status = 'เชื่อมต่อไม่สำเร็จ: $e';
      });
    }
  }

  Future<void> _onWsMessage(dynamic raw) async {
    final txt = raw is String ? raw : utf8.decode(raw as List<int>);
    Map<String, dynamic> msg;
    try {
      msg = Map<String, dynamic>.from(jsonDecode(txt) as Map);
    } catch (_) {
      return;
    }

    final sc = msg['serverContent'];
    if (sc is Map) {
      final inTr = sc['inputTranscription'];
      if (inTr is Map && inTr['text'] != null) {
        _pendingUser += inTr['text'].toString();
      }
      final outTr = sc['outputTranscription'];
      if (outTr is Map && outTr['text'] != null) {
        _pendingAssistant += outTr['text'].toString();
      }
      final mt = sc['modelTurn'];
      if (mt is Map && mt['parts'] is List) {
        for (final p in mt['parts'] as List) {
          if (p is Map && p['text'] != null) {
            _pendingAssistant += p['text'].toString();
          }
        }
      }
      if (sc['turnComplete'] == true) {
        await _flushVoiceTurn();
      }
      if (mounted) setState(() {});
    }

    final tc = msg['toolCall'];
    if (tc is Map && tc['functionCalls'] is List) {
      final responses = <Map<String, dynamic>>[];
      for (final fc in tc['functionCalls'] as List) {
        if (fc is! Map) continue;
        final fname = (fc['name'] ?? '').toString();
        final fid = (fc['id'] ?? '').toString();
        final fargs = fc['args'] is Map
            ? Map<String, dynamic>.from(fc['args'] as Map)
            : <String, dynamic>{};
        try {
          final res = await widget.api.executeVoiceTool(
            tool: fname,
            args: fargs,
            profile: _activeProfile,
            sessionId: _activeSessionId,
          );
          responses.add({
            'id': fid,
            'name': fname,
            'response': {'result': res['result'] ?? res['error'] ?? 'ok'},
          });
        } catch (e) {
          responses.add({
            'id': fid,
            'name': fname,
            'response': {'error': e.toString()},
          });
        }
      }
      if (responses.isNotEmpty && _ws != null) {
        _ws!.sink.add(jsonEncode({
          'toolResponse': {'functionResponses': responses}
        }));
      }
    }
  }

  Future<void> _flushVoiceTurn() async {
    final u = _pendingUser.trim();
    final a = _pendingAssistant.trim();
    if (u.isEmpty && a.isEmpty) return;
    _pendingUser = '';
    _pendingAssistant = '';
    if (u.isNotEmpty) {
      _transcript.add(PrismaMessage(role: 'user', content: u, channel: 'voice'));
    }
    if (a.isNotEmpty) {
      _transcript.add(PrismaMessage(role: 'assistant', content: a, channel: 'voice'));
    }
    if (_activeSessionId.isNotEmpty) {
      try {
        await widget.api.saveVoiceTurn(
          sessionId: _activeSessionId,
          userText: u,
          assistantText: a,
          profileId: _activeProfile,
        );
      } catch (_) {}
    }
  }

  void _sendTextToLive() {
    final txt = _textCtrl.text.trim();
    if (txt.isEmpty || !_connected || _ws == null) return;
    _textCtrl.clear();
    _pendingUser = txt;
    _ws!.sink.add(jsonEncode({
      'realtimeInput': {'text': txt}
    }));
  }

  void _disconnect() {
    _flushVoiceTurn();
    _wsSub?.cancel();
    _wsSub = null;
    _ws?.sink.close();
    _ws = null;
    _connected = false;
  }

  @override
  Widget build(BuildContext context) {
    final jobs = widget.latestEvent?.voiceJobs ?? const [];
    return Column(
      children: [
        Container(
          width: double.infinity,
          padding: const EdgeInsets.all(14),
          color: const Color(0xFF121826),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Icon(
                    _connected ? Icons.graphic_eq_rounded : Icons.mic_none_rounded,
                    color: _connected ? Colors.lightBlueAccent : Colors.grey,
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      _status,
                      style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
                    ),
                  ),
                  FilledButton(
                    onPressed: _connecting
                        ? null
                        : (_connected
                            ? () => setState(_disconnect)
                            : _connect),
                    style: FilledButton.styleFrom(
                      backgroundColor: _connected ? Colors.redAccent : null,
                    ),
                    child: Text(_connected ? 'วางสาย' : 'เชื่อมต่อ Voice'),
                  ),
                ],
              ),
              if (jobs.isNotEmpty) ...[
                const SizedBox(height: 10),
                SizedBox(
                  height: 40,
                  child: ListView.separated(
                    scrollDirection: Axis.horizontal,
                    itemCount: jobs.length,
                    separatorBuilder: (_, __) => const SizedBox(width: 8),
                    itemBuilder: (_, idx) {
                      final j = jobs[idx];
                      final needsApproval = j.status == 'awaiting_approval';
                      return InputChip(
                        label: Text('${j.title} · ${j.status}'),
                        backgroundColor: needsApproval
                            ? Colors.amber.withOpacity(0.2)
                            : const Color(0xFF182133),
                        onPressed: needsApproval
                            ? () => widget.api.approveVoiceJob(
                                  jobId: j.jobId,
                                  approved: true,
                                )
                            : null,
                      );
                    },
                  ),
                ),
              ],
            ],
          ),
        ),
        Expanded(
          child: ListView.builder(
            padding: const EdgeInsets.all(12),
            itemCount: _transcript.length,
            itemBuilder: (_, idx) {
              final m = _transcript[idx];
              final isU = m.role == 'user';
              return Align(
                alignment: isU ? Alignment.centerRight : Alignment.centerLeft,
                child: Container(
                  margin: const EdgeInsets.symmetric(vertical: 4),
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: isU ? const Color(0xFF1E3A8A) : const Color(0xFF182133),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Text('${m.channel == 'voice' ? '🎙️ ' : ''}${m.content}'),
                ),
              );
            },
          ),
        ),
        SafeArea(
          top: false,
          child: Padding(
            padding: const EdgeInsets.fromLTRB(12, 6, 12, 10),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _textCtrl,
                    onSubmitted: (_) => _sendTextToLive(),
                    decoration: const InputDecoration(
                      hintText: 'ส่งข้อความเข้า Gemini Live Session...',
                      border: OutlineInputBorder(),
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                IconButton.filled(
                  onPressed: _connected ? _sendTextToLive : null,
                  icon: const Icon(Icons.send_rounded),
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}
