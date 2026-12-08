import 'package:flutter/material.dart';
import '../models/prisma_models.dart';
import '../services/prisma_api_client.dart';

class ChatScreen extends StatefulWidget {
  final PrismaApiClient api;
  final PrismaEvent? latestEvent;

  const ChatScreen({
    super.key,
    required this.api,
    this.latestEvent,
  });

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  final _msgCtrl = TextEditingController();
  final _scrollCtrl = ScrollController();

  bool _loading = true;
  bool _sending = false;
  String _activeProfile = 'prisma';
  String _activeSessionId = '';
  List<PrismaProfile> _profiles = const [];
  List<PrismaSession> _sessions = const [];
  List<PrismaMessage> _messages = const [];
  String _error = '';

  @override
  void initState() {
    super.initState();
    _refresh();
  }

  @override
  void didUpdateWidget(covariant ChatScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    final oldExecVer = oldWidget.latestEvent?.execution['version'];
    final newExecVer = widget.latestEvent?.execution['version'];
    final newType = widget.latestEvent?.eventType;
    if (oldExecVer != newExecVer || newType == 'chat_done') {
      _refresh(silent: true);
    }
  }

  @override
  void dispose() {
    _msgCtrl.dispose();
    _scrollCtrl.dispose();
    super.dispose();
  }

  Future<void> _refresh({bool silent = false}) async {
    if (!silent && mounted) setState(() => _loading = true);
    try {
      final results = await Future.wait([
        widget.api.getState(),
        widget.api.listProfiles(),
        widget.api.listSessions(),
      ]);
      final st = results[0] as Map<String, dynamic>;
      final profs = results[1] as List<PrismaProfile>;
      final sessList = results[2] as List<PrismaSession>;
      final rawMsgs = (st['messages'] as List?) ?? const [];
      if (!mounted) return;
      setState(() {
        _activeProfile = (st['active_profile'] ?? 'prisma').toString();
        _activeSessionId = (st['session_id'] ?? '').toString();
        _profiles = profs;
        _sessions = sessList;
        _messages = rawMsgs
            .whereType<Map>()
            .map((e) => PrismaMessage.fromJson(Map<String, dynamic>.from(e)))
            .where((m) =>
                (m.role == 'user' || m.role == 'assistant') &&
                m.content.trim().isNotEmpty)
            .toList();
        _error = '';
        _loading = false;
      });
      _scrollToBottom();
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.toString();
        _loading = false;
      });
    }
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scrollCtrl.hasClients) {
        _scrollCtrl.animateTo(
          _scrollCtrl.position.maxScrollExtent,
          duration: const Duration(milliseconds: 220),
          curve: Curves.easeOut,
        );
      }
    });
  }

  Future<void> _send() async {
    final text = _msgCtrl.text.trim();
    if (text.isEmpty || _sending) return;
    _msgCtrl.clear();
    setState(() {
      _sending = true;
      _messages = [..._messages, PrismaMessage(role: 'user', content: text)];
    });
    _scrollToBottom();
    try {
      await widget.api.sendChat(
        message: text,
        role: _activeProfile,
        sessionId: _activeSessionId,
        asyncRun: true,
      );
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('ส่งไม่สำเร็จ: $e')),
        );
      }
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  Future<void> _createNewRoom() async {
    final ctrl = TextEditingController();
    final title = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('สร้างห้องแชทใหม่'),
        content: TextField(
          controller: ctrl,
          autofocus: true,
          decoration: const InputDecoration(hintText: 'ชื่อห้อง (เช่น งานโปรเจกต์)'),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('ยกเลิก'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(ctx, ctrl.text.trim()),
            child: const Text('สร้าง'),
          ),
        ],
      ),
    );
    if (title == null) return;
    await widget.api.createSession(
      title: title.isEmpty ? 'แชทมือถือใหม่' : title,
      profileId: _activeProfile,
    );
    await _refresh();
  }

  @override
  Widget build(BuildContext context) {
    final exec = widget.latestEvent?.execution ?? const {};
    final isRunning = exec['is_running'] == true;
    final pendingApproval = exec['pending_approval'] is Map
        ? Map<String, dynamic>.from(exec['pending_approval'] as Map)
        : null;

    return Column(
      children: [
        // Top Profile + Room Bar
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
          decoration: BoxDecoration(
            color: const Color(0xFF121826),
            border: Border(bottom: BorderSide(color: Colors.white.withOpacity(0.08))),
          ),
          child: Row(
            children: [
              DropdownButton<String>(
                value: _profiles.any((p) => p.id == _activeProfile)
                    ? _activeProfile
                    : null,
                hint: Text('@$_activeProfile'),
                underline: const SizedBox.shrink(),
                items: _profiles
                    .map((p) => DropdownMenuItem(
                          value: p.id,
                          child: Text('${p.emoji} @${p.id}'),
                        ))
                    .toList(),
                onChanged: (v) async {
                  if (v == null) return;
                  await widget.api.activateProfile(v);
                  await _refresh();
                },
              ),
              const SizedBox(width: 8),
              Expanded(
                child: DropdownButton<String>(
                  isExpanded: true,
                  value: _sessions.any((s) => s.id == _activeSessionId)
                      ? _activeSessionId
                      : null,
                  hint: const Text('เลือกห้องแชท'),
                  underline: const SizedBox.shrink(),
                  items: _sessions
                      .map((s) => DropdownMenuItem(
                            value: s.id,
                            child: Text(
                              s.title,
                              overflow: TextOverflow.ellipsis,
                            ),
                          ))
                      .toList(),
                  onChanged: (sid) async {
                    if (sid == null) return;
                    await widget.api.resumeSession(sid);
                    await _refresh();
                  },
                ),
              ),
              IconButton(
                icon: const Icon(Icons.add_comment_outlined),
                tooltip: 'สร้างห้องใหม่',
                onPressed: _createNewRoom,
              ),
              IconButton(
                icon: const Icon(Icons.refresh_rounded),
                tooltip: 'รีเฟรช',
                onPressed: () => _refresh(),
              ),
            ],
          ),
        ),

        // Live Running Banner
        if (isRunning)
          Container(
            width: double.infinity,
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
            color: Colors.blue.withOpacity(0.16),
            child: Row(
              children: [
                const SizedBox(
                  width: 14,
                  height: 14,
                  child: CircularProgressIndicator(strokeWidth: 2),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    (exec['detail'] ?? exec['current_phase'] ?? 'กำลังทำงาน...')
                        .toString(),
                    style: const TextStyle(fontSize: 12.5, color: Colors.lightBlueAccent),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
                TextButton(
                  onPressed: () => widget.api.stopExecution(),
                  child: const Text('หยุด', style: TextStyle(color: Colors.redAccent)),
                ),
              ],
            ),
          ),

        // Inline Pending Approval Card
        if (pendingApproval != null)
          Container(
            margin: const EdgeInsets.all(10),
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: Colors.amber.withOpacity(0.14),
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: Colors.amberAccent.withOpacity(0.5)),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  '🔐 ขออนุญาตรันคำสั่ง / เครื่องมือ',
                  style: TextStyle(fontWeight: FontWeight.bold, color: Colors.amberAccent),
                ),
                const SizedBox(height: 4),
                Text(
                  (pendingApproval['command'] ??
                          pendingApproval['target'] ??
                          pendingApproval.toString())
                      .toString(),
                  style: const TextStyle(fontFamily: 'monospace', fontSize: 12),
                ),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 8,
                  children: [
                    FilledButton(
                      onPressed: () => widget.api.approveExecution(approved: true),
                      child: const Text('อนุญาต'),
                    ),
                    OutlinedButton(
                      onPressed: () => widget.api
                          .approveExecution(approved: true, allowAlways: true),
                      child: const Text('อนุญาตเสมอ'),
                    ),
                    TextButton(
                      onPressed: () => widget.api.approveExecution(approved: false),
                      child: const Text('ปฏิเสธ', style: TextStyle(color: Colors.redAccent)),
                    ),
                  ],
                ),
              ],
            ),
          ),

        // Messages List
        Expanded(
          child: _loading
              ? const Center(child: CircularProgressIndicator())
              : _error.isNotEmpty
                  ? Center(
                      child: Padding(
                        padding: const EdgeInsets.all(20),
                        child: Text(
                          'เชื่อมต่อไม่สำเร็จ: $_error\nกรุณาตั้งค่า URL/API Key ในแท็บ Settings',
                          textAlign: TextAlign.center,
                        ),
                      ),
                    )
                  : ListView.builder(
                      controller: _scrollCtrl,
                      padding: const EdgeInsets.all(12),
                      itemCount: _messages.length,
                      itemBuilder: (ctx, i) {
                        final m = _messages[i];
                        final isUser = m.role == 'user';
                        return Align(
                          alignment: isUser ? Alignment.centerRight : Alignment.centerLeft,
                          child: Container(
                            margin: const EdgeInsets.symmetric(vertical: 4),
                            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                            constraints: BoxConstraints(
                              maxWidth: MediaQuery.of(context).size.width * 0.82,
                            ),
                            decoration: BoxDecoration(
                              color: isUser
                                  ? const Color(0xFF1E3A8A)
                                  : const Color(0xFF182133),
                              borderRadius: BorderRadius.circular(14),
                            ),
                            child: SelectableText(
                              '${m.channel == 'voice' ? '🎙️ ' : ''}${m.content}',
                              style: const TextStyle(fontSize: 14, height: 1.45),
                            ),
                          ),
                        );
                      },
                    ),
        ),

        // Composer
        SafeArea(
          top: false,
          child: Container(
            padding: const EdgeInsets.fromLTRB(12, 8, 12, 10),
            decoration: BoxDecoration(
              color: const Color(0xFF121826),
              border: Border(top: BorderSide(color: Colors.white.withOpacity(0.08))),
            ),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _msgCtrl,
                    minLines: 1,
                    maxLines: 4,
                    textInputAction: TextInputAction.send,
                    onSubmitted: (_) => _send(),
                    decoration: InputDecoration(
                      hintText: 'พิมพ์คุยกับ @$_activeProfile...',
                      border: OutlineInputBorder(
                        borderRadius: BorderRadius.circular(20),
                      ),
                      contentPadding: const EdgeInsets.symmetric(
                        horizontal: 14,
                        vertical: 10,
                      ),
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                IconButton.filled(
                  onPressed: _sending ? null : _send,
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
