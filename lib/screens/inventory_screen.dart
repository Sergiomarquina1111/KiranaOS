import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../state/providers.dart';
import '../theme/app_theme.dart';
import '../widgets/stat_card.dart';

/// Phase 5a live wrapper (Phase 5b enriches with search, velocity filters & PO drafts).
class InventoryScreen extends ConsumerWidget {
  const InventoryScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final currency = NumberFormat.currency(locale: 'en_IN', symbol: '₹', decimalDigits: 0);
    final velAsync = ref.watch(inventoryVelocityProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Inventory Velocity')),
      body: SafeArea(
        child: velAsync.when(
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (e, _) => Center(child: Text('Failed to load inventory: $e')),
          data: (vel) => ListView(
            padding: const EdgeInsets.all(AppSpacing.md),
            children: [
              Row(
                children: [
                  Expanded(
                    child: StatCard(
                      label: 'ACTIVE SKUS',
                      value: '${vel.totalSkus}',
                      note: '30d revenue ${currency.format(vel.totalRevenue)}',
                    ),
                  ),
                  const SizedBox(width: AppSpacing.sm),
                  Expanded(
                    child: StatCard(
                      label: 'DEAD STOCK',
                      value: currency.format(vel.deadStock.totalDeadStockCapital),
                      note: '${vel.deadStock.deadSkuCount} inactive SKUs',
                      accentColor: AppColors.danger,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: AppSpacing.lg),
              ...vel.items.map(
                (it) => Container(
                  margin: const EdgeInsets.only(bottom: AppSpacing.sm),
                  padding: const EdgeInsets.all(AppSpacing.md),
                  decoration: BoxDecoration(
                    color: AppColors.surface,
                    borderRadius: BorderRadius.circular(AppRadius.md),
                    border: Border.all(color: AppColors.border),
                  ),
                  child: Row(
                    children: [
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(it.name, style: AppText.body.copyWith(fontWeight: FontWeight.w700)),
                            Text(
                              'Stock: ${it.stock} · ${it.ewmaDailyVelocity.toStringAsFixed(2)}/d · ~${it.daysOfStock.toStringAsFixed(1)}d',
                              style: AppText.bodyMuted.copyWith(fontSize: 12.5),
                            ),
                          ],
                        ),
                      ),
                      StatusPill(
                        text: '${it.abcClass} · ${it.velocityClass}',
                        background: AppColors.primarySoft,
                        foreground: AppColors.primaryDark,
                      ),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
