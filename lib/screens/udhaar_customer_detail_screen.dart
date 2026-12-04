import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../theme/app_theme.dart';
import '../models/models.dart';
import '../widgets/stat_card.dart';

class UdhaarCustomerDetailScreen extends StatelessWidget {
  final UdhaarCustomer customer;

  const UdhaarCustomerDetailScreen({super.key, required this.customer});

  @override
  Widget build(BuildContext context) {
    final currency = NumberFormat.currency(locale: 'en_IN', symbol: '₹', decimalDigits: 0);

    return Scaffold(
      appBar: AppBar(title: Text(customer.name)),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(AppSpacing.md, 0, AppSpacing.md, AppSpacing.xxl),
          children: [
            Container(
              padding: const EdgeInsets.all(AppSpacing.lg),
              decoration: BoxDecoration(
                color: AppColors.surface,
                borderRadius: BorderRadius.circular(AppRadius.lg),
                border: Border.all(color: AppColors.border),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('OUTSTANDING BALANCE', style: AppText.label),
                  const SizedBox(height: 6),
                  Text(currency.format(customer.outstanding), style: AppText.figureLg),
                  const SizedBox(height: 6),
                  Row(
                    children: [
                      Icon(Icons.phone_outlined, size: 14, color: AppColors.muted),
                      const SizedBox(width: 4),
                      Text(customer.phone, style: AppText.bodyMuted),
                      const Spacer(),
                      if (customer.isOverdue)
                        const StatusPill(text: 'Overdue', background: AppColors.dangerSoft, foreground: AppColors.danger)
                      else
                        const StatusPill(text: 'On track', background: AppColors.successSoft, foreground: AppColors.success),
                    ],
                  ),
                ],
              ),
            ),
            const SizedBox(height: AppSpacing.md),
            Row(
              children: [
                Expanded(
                  child: OutlinedButton.icon(
                    onPressed: () {
                      ScaffoldMessenger.of(context).showSnackBar(
                        const SnackBar(content: Text('WhatsApp reminder sent')),
                      );
                    },
                    icon: const Icon(Icons.chat_bubble_outline, size: 18),
                    label: const Text('Send reminder'),
                  ),
                ),
                const SizedBox(width: AppSpacing.sm),
                Expanded(
                  child: ElevatedButton.icon(
                    onPressed: () {
                      ScaffoldMessenger.of(context).showSnackBar(
                        const SnackBar(content: Text('Marked as paid')),
                      );
                    },
                    icon: const Icon(Icons.check_circle_outline, size: 18),
                    label: const Text('Mark paid'),
                  ),
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.lg),
            const SectionHeader(title: 'History'),
            const SizedBox(height: AppSpacing.sm),
            Container(
              decoration: BoxDecoration(
                color: AppColors.surface,
                borderRadius: BorderRadius.circular(AppRadius.md),
                border: Border.all(color: AppColors.border),
              ),
              child: Column(
                children: List.generate(customer.entries.length, (i) {
                  final e = customer.entries[i];
                  final isLast = i == customer.entries.length - 1;
                  return Container(
                    padding: const EdgeInsets.symmetric(horizontal: AppSpacing.md, vertical: 12),
                    decoration: BoxDecoration(
                      border: isLast ? null : const Border(bottom: BorderSide(color: AppColors.border)),
                    ),
                    child: Row(
                      children: [
                        Icon(
                          e.isPayment ? Icons.south_west_rounded : Icons.north_east_rounded,
                          size: 16,
                          color: e.isPayment ? AppColors.success : AppColors.danger,
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(e.note, style: AppText.body),
                              Text(DateFormat.yMMMd().format(e.date), style: AppText.bodyMuted.copyWith(fontSize: 12)),
                            ],
                          ),
                        ),
                        Text(
                          '${e.isPayment ? '-' : '+'}${currency.format(e.amount)}',
                          style: AppText.body.copyWith(
                            fontWeight: FontWeight.w700,
                            color: e.isPayment ? AppColors.success : AppColors.ink,
                          ),
                        ),
                      ],
                    ),
                  );
                }),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
