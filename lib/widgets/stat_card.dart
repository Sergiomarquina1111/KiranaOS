import 'package:material_ui/material_ui.dart';
import '../theme/app_theme.dart';

/// A compact metric card — label, big Fraunces figure, optional trend note.
class StatCard extends StatelessWidget {
  final String label;
  final String value;
  final String? note;
  final Color? accentColor;
  final IconData? icon;

  const StatCard({
    super.key,
    required this.label,
    required this.value,
    this.note,
    this.accentColor,
    this.icon,
  });

  @override
  Widget build(BuildContext context) {
    final color = accentColor ?? AppColors.primary;
    return Container(
      padding: const EdgeInsets.all(AppSpacing.md),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(AppRadius.md),
        border: Border.all(color: AppColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              if (icon != null) ...[
                Icon(icon, size: 16, color: color),
                const SizedBox(width: 6),
              ],
              Expanded(
                child: Text(label, style: AppText.label, maxLines: 1, overflow: TextOverflow.ellipsis),
              ),
            ],
          ),
          const SizedBox(height: 10),
          Text(value, style: AppText.figure),
          if (note != null) ...[
            const SizedBox(height: 4),
            Text(note!, style: AppText.bodyMuted.copyWith(fontSize: 12.5)),
          ],
        ],
      ),
    );
  }
}

/// A small coloured pill used for status labels ("Overdue", "Dead stock" etc).
class StatusPill extends StatelessWidget {
  final String text;
  final Color background;
  final Color foreground;

  const StatusPill({
    super.key,
    required this.text,
    required this.background,
    required this.foreground,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(20),
      ),
      child: Text(
        text,
        style: AppText.label.copyWith(color: foreground, fontSize: 11.5),
      ),
    );
  }
}

/// Section header used across dashboard-style screens.
class SectionHeader extends StatelessWidget {
  final String title;
  final String? actionLabel;
  final VoidCallback? onAction;

  const SectionHeader({
    super.key,
    required this.title,
    this.actionLabel,
    this.onAction,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(title, style: AppText.h2),
        if (actionLabel != null)
          GestureDetector(
            onTap: onAction,
            child: Text(
              actionLabel!,
              style: AppText.label.copyWith(color: AppColors.primary, fontSize: 13),
            ),
          ),
      ],
    );
  }
}
