import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../theme/app_theme.dart';
import '../data/mock_data.dart';
import '../models/models.dart';
import '../widgets/stat_card.dart';

class InventoryScreen extends StatelessWidget {
  const InventoryScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final currency = NumberFormat.currency(locale: 'en_IN', symbol: '₹', decimalDigits: 0);
    final deadStock = MockData.inventory.where((i) => i.status == StockStatus.dead).toList();
    final reorder = MockData.inventory.where((i) => i.status == StockStatus.reorder).toList();
    final fastMoving = MockData.inventory.where((i) => i.status == StockStatus.fastMoving).toList();

    return Scaffold(
      appBar: AppBar(title: const Text('Inventory intelligence')),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(AppSpacing.md, 0, AppSpacing.md, AppSpacing.xxl),
          children: [
            Row(
              children: [
                Expanded(
                  child: StatCard(
                    label: 'CAPITAL EFFICIENCY',
                    value: '76%',
                    note: 'Based on 30-day turnover',
                    icon: Icons.speed_rounded,
                  ),
                ),
                const SizedBox(width: AppSpacing.sm),
                Expanded(
                  child: StatCard(
                    label: 'DEAD STOCK',
                    value: currency.format(MockData.deadStockCapital),
                    note: '${deadStock.length} SKUs frozen',
                    icon: Icons.warning_amber_rounded,
                    accentColor: AppColors.danger,
                  ),
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.lg),

            if (reorder.isNotEmpty) ...[
              const SectionHeader(title: 'Reorder now'),
              const SizedBox(height: AppSpacing.sm),
              ...reorder.map((i) => _InventoryTile(item: i, currency: currency)),
              const SizedBox(height: AppSpacing.lg),
            ],

            if (deadStock.isNotEmpty) ...[
              const SectionHeader(title: 'Dead stock — capital locked'),
              const SizedBox(height: AppSpacing.sm),
              ...deadStock.map((i) => _InventoryTile(item: i, currency: currency)),
              const SizedBox(height: AppSpacing.lg),
            ],

            const SectionHeader(title: 'Fast-moving SKUs'),
            const SizedBox(height: AppSpacing.sm),
            ...fastMoving.map((i) => _InventoryTile(item: i, currency: currency)),
          ],
        ),
      ),
    );
  }
}

class _InventoryTile extends StatelessWidget {
  final InventoryItem item;
  final NumberFormat currency;

  const _InventoryTile({required this.item, required this.currency});

  StatusPill get _pill {
    switch (item.status) {
      case StockStatus.dead:
        return const StatusPill(text: 'Dead stock', background: AppColors.dangerSoft, foreground: AppColors.danger);
      case StockStatus.reorder:
        return const StatusPill(text: 'Reorder', background: AppColors.accentSoft, foreground: Color(0xFF8A5A16));
      case StockStatus.fastMoving:
        return const StatusPill(text: 'Fast-moving', background: AppColors.successSoft, foreground: AppColors.success);
      case StockStatus.slowMoving:
        return const StatusPill(text: 'Slow-moving', background: AppColors.background, foreground: AppColors.muted);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: AppSpacing.sm),
      child: Container(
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
                  Text(item.name, style: AppText.body.copyWith(fontWeight: FontWeight.w700)),
                  const SizedBox(height: 4),
                  Text(
                    '${item.unitsInStock} in stock · ${item.unitsSoldLast30d} sold / 30d',
                    style: AppText.bodyMuted.copyWith(fontSize: 12.5),
                  ),
                ],
              ),
            ),
            Column(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                _pill,
                const SizedBox(height: 6),
                Text(currency.format(item.capitalLocked), style: AppText.bodyMuted.copyWith(fontSize: 12.5)),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
