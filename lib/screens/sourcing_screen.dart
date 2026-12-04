import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../theme/app_theme.dart';
import '../data/mock_data.dart';
import '../models/models.dart';
import '../widgets/stat_card.dart';

class SourcingScreen extends StatelessWidget {
  const SourcingScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final currency = NumberFormat.currency(locale: 'en_IN', symbol: '₹', decimalDigits: 0);
    final totalSavings = MockData.sourcingItems.fold<double>(
      0,
      (sum, item) => sum + (item.worstPrice - item.bestPrice),
    );

    return Scaffold(
      appBar: AppBar(title: const Text('Sourcing · ONDC')),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(AppSpacing.md, 0, AppSpacing.md, AppSpacing.xxl),
          children: [
            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(AppSpacing.lg),
              decoration: BoxDecoration(
                color: AppColors.accent,
                borderRadius: BorderRadius.circular(AppRadius.lg),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('MANUFACTURER-DIRECT SAVINGS', style: AppText.label.copyWith(color: AppColors.primaryDark)),
                  const SizedBox(height: 6),
                  Text(currency.format(totalSavings), style: AppText.figureLg.copyWith(color: AppColors.primaryDark)),
                  const SizedBox(height: 4),
                  Text(
                    'available this week by ordering via ONDC instead of local distributors',
                    style: AppText.body.copyWith(color: AppColors.primaryDark.withOpacity(0.8)),
                  ),
                ],
              ),
            ),
            const SizedBox(height: AppSpacing.lg),
            const SectionHeader(title: 'Compare prices'),
            const SizedBox(height: AppSpacing.sm),
            ...MockData.sourcingItems.map((item) => _SourcingCard(item: item, currency: currency)),
          ],
        ),
      ),
    );
  }
}

class _SourcingCard extends StatelessWidget {
  final SourcingItem item;
  final NumberFormat currency;

  const _SourcingCard({required this.item, required this.currency});

  @override
  Widget build(BuildContext context) {
    final sortedQuotes = [...item.quotes]..sort((a, b) => a.price.compareTo(b.price));

    return Container(
      margin: const EdgeInsets.only(bottom: AppSpacing.sm),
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
              Expanded(child: Text(item.itemName, style: AppText.body.copyWith(fontWeight: FontWeight.w700))),
              StatusPill(
                text: '${item.savingsPct.toStringAsFixed(0)}% cheaper',
                background: AppColors.successSoft,
                foreground: AppColors.success,
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.sm),
          ...sortedQuotes.map((q) => Padding(
                padding: const EdgeInsets.symmetric(vertical: 5),
                child: Row(
                  children: [
                    Icon(
                      q.isOndc ? Icons.verified_rounded : Icons.local_shipping_outlined,
                      size: 16,
                      color: q.isBestPrice ? AppColors.primary : AppColors.faint,
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        q.supplierName,
                        style: AppText.bodyMuted.copyWith(
                          color: q.isBestPrice ? AppColors.ink : AppColors.muted,
                          fontWeight: q.isBestPrice ? FontWeight.w700 : FontWeight.w500,
                        ),
                      ),
                    ),
                    Text(
                      currency.format(q.price),
                      style: AppText.bodyMuted.copyWith(
                        color: q.isBestPrice ? AppColors.primary : AppColors.muted,
                        fontWeight: q.isBestPrice ? FontWeight.w700 : FontWeight.w500,
                      ),
                    ),
                  ],
                ),
              )),
          const SizedBox(height: AppSpacing.sm),
          SizedBox(
            width: double.infinity,
            child: OutlinedButton(
              onPressed: () {
                ScaffoldMessenger.of(context).showSnackBar(
                  const SnackBar(content: Text('Order placed with best-price supplier')),
                );
              },
              child: const Text('Order at best price'),
            ),
          ),
        ],
      ),
    );
  }
}
