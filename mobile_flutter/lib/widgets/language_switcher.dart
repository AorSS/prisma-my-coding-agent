import 'package:flutter/material.dart';
import '../services/i18n_service.dart';

class PrismaLanguageSwitcher extends StatelessWidget {
  final PrismaI18nService i18nService;
  final ValueChanged<String>? onChanged;

  const PrismaLanguageSwitcher({
    super.key,
    required this.i18nService,
    this.onChanged,
  });

  @override
  Widget build(BuildContext context) {
    return DropdownButton<String>(
      value: i18nService.currentLocale,
      items: i18nService.availableLocales
          .map(
            (loc) => DropdownMenuItem<String>(
              value: loc['code'] ?? 'th',
              child: Text(loc['name'] ?? loc['code'] ?? 'th'),
            ),
          )
          .toList(),
      onChanged: (next) async {
        if (next == null) return;
        await i18nService.setLocale(next);
        onChanged?.call(next);
      },
    );
  }
}
