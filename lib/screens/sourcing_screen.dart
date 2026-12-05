import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/models.dart';
import '../state/providers.dart';
import '../theme/app_theme.dart';
import '../widgets/stat_card.dart';

class SourcingScreen extends ConsumerStatefulWidget {
  const SourcingScreen({super.key});

  @override
  ConsumerState<SourcingScreen> createState() => _SourcingScreenState();
}

class _SourcingScreenState extends ConsumerState<SourcingScreen> {
  bool _drafting = false;
  String? _confirmingActionId;
  String? _bannerMsg;

  Future<void> _refresh() async {
    ref.invalidate(inventoryVelocityProvider);
    ref.invalidate(agentRunsProvider);
    ref.invalidate(purchaseOrdersProvider);
    try {
      await ref.read(inventoryVelocityProvider.future);
    } catch (_) {}
  }

  Future<void> _draftCombinedPo() async {
    setState(() {
      _drafting = true;
      _bannerMsg = null;
    });
    try {
      await ref.read(kiranaRepositoryProvider).draftPurchaseOrder();
      ref.invalidate(agentRunsProvider);
      if (!mounted) return;
      setState(() {
        _drafting = false;
        _bannerMsg = 'Created a new Draft PO below. Review and Confirm to place order.';
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _drafting = false;
        _bannerMsg = 'Draft PO failed: $e';
      });
    }
  }

  Future<void> _confirmDraftPo(ActionCard card) async {
    setState(() {
      _confirmingActionId = card.actionId;
      _bannerMsg = null;
    });
    try {
      await ref.read(kiranaRepositoryProvider).confirmAction(
            actionId: card.actionId,
            confirmationToken: card.confirmationToken,
          );
      ref.invalidate(agentRunsProvider);
      ref.invalidate(purchaseOrdersProvider);
      ref.invalidate(inventoryVelocityProvider);
      if (!mounted) return;
      setState(() {
        _confirmingActionId = null;
        _bannerMsg = 'Confirmed PO "${card.title}" successfully!';
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _confirmingActionId = null;
        _bannerMsg = 'Confirmation failed: $e';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final currency = NumberFormat.currency(locale: 'en_IN', symbol: '₹', decimalDigits: 0);
    final velAsync = ref.watch(inventoryVelocityProvider);
    final runsAsync = ref.watch(agentRunsProvider);
    final posAsync = ref.watch(purchaseOrdersProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Sourcing · ONDC & POs')),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: _refresh,
          child: velAsync.when(
            loading: () => const Center(child: CircularProgressIndicator()),
            error: (e, _) => ListView(
              padding: const EdgeInsets.all(AppSpacing.lg),
              children: [
                Text('Failed to load sourcing recommendations: $e', style: const TextStyle(color: AppColors.danger)),
                const SizedBox(height: AppSpacing.sm),
                ElevatedButton(onPressed: _refresh, child: const Text('Retry')),
              ],
            ),
            data: (vel) {
              // Ranked by priorityScore (urgency * margin) descending
              final rankedRestock = [...vel.reorderRecommendations]
                ..sort((a, b) => (b.priorityScore ?? 0).compareTo(a.priorityScore ?? 0));

              final totalSpreadSavings = rankedRestock.fold<double>(
                0,
                (sum, item) => sum + item.quoteSavingsAmount * (item.suggestedReorderQty ?? 1),
              );

              // Extract PO drafts from recent agent runs
              final poCards = <ActionCard>[];
              final runs = runsAsync.valueOrNull ?? const <AgentChatResponse>[];
              for (final r in runs) {
                for (final c in r.actionCards) {
                  if (c.actionType == 'create_purchase_order') {
                    poCards.add(c);
                  }
                }
              }

              return ListView(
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
                        Text('ONDC SPREAD SAVINGS OPPORTUNITY', style: AppText.label.copyWith(color: AppColors.primaryDark)),
                        const SizedBox(height: 6),
                        Text(currency.format(totalSpreadSavings), style: AppText.figureLg.copyWith(color: AppColors.primaryDark)),
                        const SizedBox(height: 4),
                        Text(
                          '${rankedRestock.length} SKUs ranked by stockout urgency x margin',
                          style: AppText.body.copyWith(color: AppColors.primaryDark.withValues(alpha: 0.85)),
                        ),
                        const SizedBox(height: AppSpacing.md),
                        SizedBox(
                          width: double.infinity,
                          child: ElevatedButton.icon(
                            style: ElevatedButton.styleFrom(
                              minimumSize: const Size.fromHeight(48),
                              backgroundColor: AppColors.primaryDark,
                            ),
                            onPressed: _drafting ? null : _draftCombinedPo,
                            icon: const Icon(Icons.add_shopping_cart),
                            label: Text(_drafting ? 'Drafting Restock PO...' : 'Draft Restock PO (Agent)'),
                          ),
                        ),
                      ],
                    ),
                  ),

                  if (_bannerMsg != null) ...[
                    const SizedBox(height: AppSpacing.md),
                    Container(
                      padding: const EdgeInsets.all(AppSpacing.md),
                      decoration: BoxDecoration(
                        color: AppColors.primarySoft,
                        borderRadius: BorderRadius.circular(AppRadius.md),
                      ),
                      child: Text(_bannerMsg!, style: AppText.body),
                    ),
                  ],

                  const SizedBox(height: AppSpacing.lg),
                  const SectionHeader(title: 'PO Drafts (Awaiting Confirmation)'),
                  const SizedBox(height: AppSpacing.sm),
                  if (runsAsync.isLoading)
                    const LinearProgressIndicator()
                  else if (poCards.isEmpty)
                    Text('No draft POs yet. Tap "Draft Restock PO" above.', style: AppText.bodyMuted)
                  else
                    ...poCards.take(5).map((card) {
                      final isConfirmed = card.status == 'confirmed';
                      final busy = _confirmingActionId == card.actionId;
                      return Container(
                        margin: const EdgeInsets.only(bottom: AppSpacing.sm),
                        padding: const EdgeInsets.all(AppSpacing.md),
                        decoration: BoxDecoration(
                          color: AppColors.surface,
                          borderRadius: BorderRadius.circular(AppRadius.md),
                          border: Border.all(color: isConfirmed ? AppColors.success : AppColors.accent),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              children: [
                                Expanded(child: Text(card.title, style: AppText.h2)),
                                StatusPill(
                                  text: card.status.toUpperCase(),
                                  background: isConfirmed ? AppColors.successSoft : AppColors.accentSoft,
                                  foreground: isConfirmed ? AppColors.success : const Color(0xFF8A5A16),
                                ),
                              ],
                            ),
                            const SizedBox(height: 4),
                            Text(card.summary, style: AppText.bodyMuted),
                            if (!isConfirmed) ...[
                              const SizedBox(height: AppSpacing.sm),
                              SizedBox(
                                width: double.infinity,
                                child: ElevatedButton.icon(
                                  style: ElevatedButton.styleFrom(minimumSize: const Size.fromHeight(44)),
                                  onPressed: busy ? null : () => _confirmDraftPo(card),
                                  icon: const Icon(Icons.verified_user_outlined, size: 18),
                                  label: Text(busy ? 'Confirming...' : 'Confirm Purchase Order'),
                                ),
                              ),
                            ],
                          ],
                        ),
                      );
                    }),

                  const SizedBox(height: AppSpacing.lg),
                  const SectionHeader(title: 'Ranked Restock & Quote Spread'),
                  const SizedBox(height: AppSpacing.sm),
                  if (rankedRestock.isEmpty)
                    Text('No SKUs need restocking right now.', style: AppText.bodyMuted)
                  else
                    ...rankedRestock.map((item) => _SourcingRestockCard(item: item, currency: currency)),

                  const SizedBox(height: AppSpacing.lg),
                  const SectionHeader(title: 'Confirmed Purchase Orders'),
                  const SizedBox(height: AppSpacing.sm),
                  posAsync.when(
                    loading: () => const LinearProgressIndicator(),
                    error: (e, _) => Text('Could not load POs: $e'),
                    data: (orders) {
                      if (orders.isEmpty) {
                        return Text('No confirmed purchase orders yet.', style: AppText.bodyMuted);
                      }
                      return Column(
                        children: orders.take(10).map((po) {
                          return Container(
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
                                      Text('${po.supplier} · ${po.lines.length} SKUs', style: AppText.body.copyWith(fontWeight: FontWeight.w700)),
                                      Text('PO #${po.id}', style: AppText.bodyMuted.copyWith(fontSize: 12)),
                                    ],
                                  ),
                                ),
                                Text(currency.format(po.totalCost), style: AppText.h2.copyWith(color: AppColors.primary)),
                              ],
                            ),
                          );
                        }).toList(),
                      );
                    },
                  ),
                ],
              );
            },
          ),
        ),
      ),
    );
  }
}

class _SourcingRestockCard extends StatelessWidget {
  final VelocityItem item;
  final NumberFormat currency;

  const _SourcingRestockCard({required this.item, required this.currency});

  @override
  Widget build(BuildContext context) {
    final sortedQuotes = [...item.supplierQuotes]..sort((a, b) => a.price.compareTo(b.price));
    final bestP = sortedQuotes.isNotEmpty ? sortedQuotes.first.price : (item.bestUnitPrice ?? item.cost);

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
              Expanded(
                child: Text(item.name, style: AppText.body.copyWith(fontWeight: FontWeight.w700)),
              ),
              if (item.urgency != null)
                StatusPill(
                  text: item.urgency!.toUpperCase(),
                  background: item.urgency == 'critical' ? AppColors.dangerSoft : AppColors.accentSoft,
                  foreground: item.urgency == 'critical' ? AppColors.danger : const Color(0xFF8A5A16),
                ),
            ],
          ),
          const SizedBox(height: 4),
          Text(
            'Reorder ${item.suggestedReorderQty ?? 0} units · Safety ${item.safetyStock?.toStringAsFixed(1) ?? "0"} · '
            'Margin ${currency.format(item.unitMargin ?? 0)} · Priority ${(item.priorityScore ?? 0).toStringAsFixed(1)}',
            style: AppText.bodyMuted.copyWith(fontSize: 12.5),
          ),
          const SizedBox(height: 8),
          if (sortedQuotes.isEmpty)
            Text('Best quote: ${item.bestSupplier ?? "ONDC Direct"} @ ${currency.format(bestP)}', style: AppText.bodyMuted)
          else
            ...sortedQuotes.map((q) {
              final isBest = (q.price - bestP).abs() < 0.01;
              return Padding(
                padding: const EdgeInsets.symmetric(vertical: 3),
                child: Row(
                  children: [
                    Icon(
                      q.isOndc ? Icons.verified_rounded : Icons.local_shipping_outlined,
                      size: 16,
                      color: isBest ? AppColors.primary : AppColors.faint,
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        '${q.supplier} (${q.leadTimeDays}d lead)',
                        style: AppText.body.copyWith(
                          fontSize: 13.5,
                          fontWeight: isBest ? FontWeight.w700 : FontWeight.w500,
                        ),
                      ),
                    ),
                    Text(
                      '₹${q.price.toStringAsFixed(2)}',
                      style: AppText.body.copyWith(
                        fontWeight: isBest ? FontWeight.w700 : FontWeight.w500,
                        color: isBest ? AppColors.primary : AppColors.muted,
                      ),
                    ),
                  ],
                ),
              );
            }),
        ],
      ),
    );
  }
}
