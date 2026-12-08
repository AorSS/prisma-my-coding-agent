import 'package:flutter/material.dart';

enum PrismaBadgeTone { neutral, ok, warn, err, info, accent }

class PrismaBadge extends StatelessWidget {
  final String label;
  final PrismaBadgeTone tone;

  const PrismaBadge({
    super.key,
    required this.label,
    this.tone = PrismaBadgeTone.neutral,
  });

  Color _color() {
    switch (tone) {
      case PrismaBadgeTone.ok:
        return const Color(0xFF10B981);
      case PrismaBadgeTone.warn:
        return const Color(0xFFF59E0B);
      case PrismaBadgeTone.err:
        return const Color(0xFFEF4444);
      case PrismaBadgeTone.info:
        return const Color(0xFF0EA5E9);
      case PrismaBadgeTone.accent:
        return const Color(0xFF6366F1);
      case PrismaBadgeTone.neutral:
        return const Color(0xFF94A3B8);
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = _color();
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: c.withOpacity(0.16),
        borderRadius: BorderRadius.circular(999),
        border: Border.all(color: c.withOpacity(0.4)),
      ),
      child: Text(
        label,
        style: TextStyle(color: c, fontSize: 11.5, fontWeight: FontWeight.w600),
      ),
    );
  }
}
