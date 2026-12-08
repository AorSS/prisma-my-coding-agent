import 'package:flutter/material.dart';

class PrismaAvatar extends StatelessWidget {
  final String? imageUrl;
  final String emoji;
  final Color backgroundColor;
  final double size;

  const PrismaAvatar({
    super.key,
    this.imageUrl,
    this.emoji = '◈',
    this.backgroundColor = const Color(0xFF6366F1),
    this.size = 38,
  });

  @override
  Widget build(BuildContext context) {
    if (imageUrl != null && imageUrl!.isNotEmpty) {
      return ClipOval(
        child: Image.network(
          imageUrl!,
          width: size,
          height: size,
          fit: BoxFit.cover,
          errorBuilder: (_, __, ___) => _fallback(),
        ),
      );
    }
    return _fallback();
  }

  Widget _fallback() {
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        color: backgroundColor,
        shape: BoxShape.circle,
      ),
      alignment: Alignment.center,
      child: Text(
        emoji,
        style: TextStyle(
          color: Colors.white,
          fontWeight: FontWeight.w700,
          fontSize: size * 0.44,
        ),
      ),
    );
  }
}
