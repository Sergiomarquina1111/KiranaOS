import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/models.dart';
import '../state/providers.dart';
import '../theme/app_theme.dart';
import '../widgets/stat_card.dart';
import 'sourcing_screen.dart';

class InventoryScreen extends ConsumerStatefulWidget {
  const InventoryScreen({super.key});

  @override
  ConsumerState<InventoryScreen> createState() => _InventoryScreenState();
}

class _InventoryScreenState extends ConsumerState<InventoryScreen> {
  String _search = '';
  String _filter = 'all'; // all | fast | medium | intermittent | reorder | dead
  String? _draftingSku;

  Future<void> _refresh() async {
    ref.invalidate(inventoryVelocityProvider);
    ref.invalidate(productsProvider);
    try {
      await ref.read(inventoryVelocityProvider.future);
    } catch (_) {}
  }

  Future<void> _draftRestockPo(VelocityItem item) async {
    setState(() => _draftingSku = item.sku);
    try {
      final repo = ref.read(kiranaRepositoryProvider);
      final run = await repo.draftPurchaseOrder(skuName: item.name);
      ref.invalidate(agentRunsProvider);
      if (!mounted) return;
      setState(() => _draftingSku = null);

      ActionCard? poCard;
      for (final card in run.actionCards) {
        if (card.actionType == 'create_purchase_order') {
          poCard = card;
          break;
        }
      }
      await showModalBottomSheet(
        context: context,
        backgroundColor: AppColors.background,
        shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(20))),
        builder: (ctx) => Padding(
          padding: const EdgeInsets.all(AppSpacing.lg),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(poCard?.title ?? 'Draft PO Ready', style: AppText.h1),
              const SizedBox(height: AppSpacing.xs),
              Text(poCard?.summary ?? run.answer, style: AppText.body),
              const SizedBox(height: AppSpacing.md),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton(
                      style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(48)),
                      onPressed: () {
                        Navigator.pop(ctx);
                        Navigator.of(context).push(
                          MaterialPageRoute(builder: (_) => const SourcingScreen()),
                        );
                      },
                      child: const Text('Open Sourcing'),
                    ),
                  ),
                  if (poCard != null) ...[
                    const SizedBox(width: AppSpacing.sm),
                    Expanded(
                      child: ElevatedButton(
                        style: ElevatedButton.styleFrom(minimumSize: const Size.fromHeight(48)),
                        onPressed: () async {
                          final navigator = Navigator.of(ctx);
                          final messenger = ScaffoldMessenger.of(context);
                          await repo.confirmAction(
                            actionId: poCard!.actionId,
                            confirmationToken: poCard.confirmationToken,
                          );
                          ref.invalidate(purchaseOrdersProvider);
                          ref.invalidate(agentRunsProvider);
                          if (ctx.mounted) navigator.pop();
                          if (mounted) {
                            messenger.showSnackBar(
                              const SnackBar(content: Text('Purchase Order confirmed!')),
                            );
                          }
                        },
                        child: const Text('Confirm PO'),
                      ),
                    ),
                  ],
                ],
              ),
            ],
          ),
        ),
      );
    } catch (e) {
      if (!mounted) return;
      setState(() => _draftingSku = null);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Could not draft PO: $e')),
      );
    }
  }

  Future<void> _showAddSkuSheet() async {
    final formKey = GlobalKey<FormState>();
    final nameCtrl = TextEditingController();
    final skuCtrl = TextEditingController();
    final priceCtrl = TextEditingController();
    final costCtrl = TextEditingController();
    final stockCtrl = TextEditingController(text: '20');
    final reorderCtrl = TextEditingController(text: '5');
    final categoryCtrl = TextEditingController(text: 'General');
    final unitCtrl = TextEditingController(text: 'pkt');
    bool saving = false;

    await showModalBottomSheet(
      context: context,
      backgroundColor: AppColors.background,
      isScrollControlled: true,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(20))),
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setSheetState) => Padding(
          padding: EdgeInsets.only(
            left: AppSpacing.lg,
            right: AppSpacing.lg,
            top: AppSpacing.lg,
            bottom: MediaQuery.of(ctx).viewInsets.bottom + AppSpacing.lg,
          ),
          child: Form(
            key: formKey,
            child: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Add / Update SKU (Manual Entry)', style: AppText.h1),
                  const SizedBox(height: AppSpacing.md),
                  TextFormField(
                    controller: nameCtrl,
                    decoration: const InputDecoration(labelText: 'Product Name'),
                    validator: (v) => (v == null || v.trim().isEmpty) ? 'Enter product name' : null,
                  ),
                  const SizedBox(height: AppSpacing.sm),
                  TextFormField(
                    controller: skuCtrl,
                    decoration: const InputDecoration(
                      labelText: 'SKU Slug (optional)',
                      hintText: 'e.g. parle-g-200g',
                    ),
                  ),
                  const SizedBox(height: AppSpacing.sm),
                  Row(
                    children: [
                      Expanded(
                        child: TextFormField(
                          controller: priceCtrl,
                          keyboardType: const TextInputType.numberWithOptions(decimal: true),
                          decoration: const InputDecoration(labelText: 'MRP Price (₹)'),
                          validator: (v) => (double.tryParse(v ?? '') ?? 0) <= 0 ? 'Valid price' : null,
                        ),
                      ),
                      const SizedBox(width: AppSpacing.sm),
                      Expanded(
                        child: TextFormField(
                          controller: costCtrl,
                          keyboardType: const TextInputType.numberWithOptions(decimal: true),
                          decoration: const InputDecoration(labelText: 'Cost Price (₹)'),
                          validator: (v) => (double.tryParse(v ?? '') ?? 0) <= 0 ? 'Valid cost' : null,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: AppSpacing.sm),
                  Row(
                    children: [
                      Expanded(
                        child: TextFormField(
                          controller: stockCtrl,
                          keyboardType: TextInputType.number,
                          decoration: const InputDecoration(labelText: 'Opening Stock'),
                        ),
                      ),
                      const SizedBox(width: AppSpacing.sm),
                      Expanded(
                        child: TextFormField(
                          controller: reorderCtrl,
                          keyboardType: TextInputType.number,
                          decoration: const InputDecoration(labelText: 'Reorder Level'),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: AppSpacing.sm),
                  Row(
                    children: [
                      Expanded(
                        child: TextFormField(
                          controller: categoryCtrl,
                          decoration: const InputDecoration(labelText: 'Category'),
                        ),
                      ),
                      const SizedBox(width: AppSpacing.sm),
                      Expanded(
                        child: TextFormField(
                          controller: unitCtrl,
                          decoration: const InputDecoration(labelText: 'Unit (pkt/kg/btl)'),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: AppSpacing.md),
                  SizedBox(
                    width: double.infinity,
                    child: ElevatedButton(
                      style: ElevatedButton.styleFrom(minimumSize: const Size.fromHeight(48)),
                      onPressed: saving
                          ? null
                          : () async {
                              if (!formKey.currentState!.validate()) return;
                              setSheetState(() => saving = true);
                              final rawName = nameCtrl.text.trim();
                              final slug = skuCtrl.text.trim().isNotEmpty
                                  ? skuCtrl.text.trim()
                                  : rawName.toLowerCase().replaceAll(RegExp(r'[^a-z0-9]+'), '-');
                              try {
                                await ref.read(kiranaRepositoryProvider).upsertProduct(
                                      sku: slug,
                                      barcode: slug,
                                      name: rawName,
                                      price: double.parse(priceCtrl.text.trim()),
                                      cost: double.parse(costCtrl.text.trim()),
                                      stock: int.tryParse(stockCtrl.text.trim()) ?? 0,
                                      reorderLevel: int.tryParse(reorderCtrl.text.trim()) ?? 5,
                                      category: categoryCtrl.text.trim(),
                                      unit: unitCtrl.text.trim(),
                                    );
                                ref.invalidate(inventoryVelocityProvider);
                                ref.invalidate(productsProvider);
                                ref.invalidate(dashboardSummaryProvider);
                                if (ctx.mounted) Navigator.pop(ctx);
                                if (mounted) {
                                  ScaffoldMessenger.of(context).showSnackBar(
                                    SnackBar(content: Text('Saved SKU "$rawName"')),
                                  );
                                }
                              } catch (e) {
                                setSheetState(() => saving = false);
                                if (mounted) {
                                  ScaffoldMessenger.of(context).showSnackBar(
                                    SnackBar(content: Text('Save failed: $e')),
                                  );
                                }
                              }
                            },
                      child: Text(saving ? 'Saving...' : 'Save SKU'),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final currency = NumberFormat.currency(locale: 'en_IN', symbol: '₹', decimalDigits: 0);
    final velAsync = ref.watch(inventoryVelocityProvider);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Inventory Velocity & ABC'),
        actions: [
          TextButton.icon(
            onPressed: () => Navigator.of(context).push(
              MaterialPageRoute(builder: (_) => const SourcingScreen()),
            ),
            icon: const Icon(Icons.local_shipping_outlined, size: 18),
            label: const Text('Sourcing'),
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        backgroundColor: AppColors.primary,
        onPressed: _showAddSkuSheet,
        icon: const Icon(Icons.add),
        label: const Text('Add SKU'),
      ),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: _refresh,
          child: velAsync.when(
            loading: () => const Center(child: CircularProgressIndicator()),
            error: (e, _) => ListView(
              padding: const EdgeInsets.all(AppSpacing.lg),
              children: [
                Text('Failed to load inventory velocity: $e', style: const TextStyle(color: AppColors.danger)),
                const SizedBox(height: AppSpacing.sm),
                ElevatedButton(onPressed: _refresh, child: const Text('Retry')),
              ],
            ),
            data: (vel) {
              final deadSkus = vel.deadStock.items.map((d) => (d['sku'] ?? '').toString()).toSet();
              final reorderSkus = vel.reorderRecommendations.map((r) => r.sku).toSet();

              final filtered = vel.items.where((item) {
                final matchesSearch = _search.isEmpty ||
                    item.name.toLowerCase().contains(_search) ||
                    item.sku.toLowerCase().contains(_search) ||
                    item.category.toLowerCase().contains(_search);
                if (!matchesSearch) return false;
                switch (_filter) {
                  case 'fast':
                    return item.velocityClass == 'fast';
                  case 'medium':
                    return item.velocityClass == 'medium';
                  case 'intermittent':
                    return item.velocityClass == 'intermittent';
                  case 'reorder':
                    return reorderSkus.contains(item.sku) || item.stock <= item.reorderLevel;
                  case 'dead':
                    return deadSkus.contains(item.sku);
                  default:
                    return true;
                }
              }).toList();

              return ListView(
                padding: const EdgeInsets.fromLTRB(AppSpacing.md, 0, AppSpacing.md, AppSpacing.xxl),
                children: [
                  // Dead-stock capital lockup banner + KPI row
                  Container(
                    padding: const EdgeInsets.all(AppSpacing.md),
                    decoration: BoxDecoration(
                      color: AppColors.dangerSoft,
                      borderRadius: BorderRadius.circular(AppRadius.md),
                      border: Border.all(color: AppColors.danger.withValues(alpha: 0.35)),
                    ),
                    child: Row(
                      children: [
                        const Icon(Icons.lock_clock_outlined, color: AppColors.danger, size: 28),
                        const SizedBox(width: AppSpacing.md),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text('DEAD STOCK CAPITAL LOCKED (${vel.deadStock.inactiveDays}D)', style: AppText.label.copyWith(color: AppColors.danger)),
                              Text(
                                '${currency.format(vel.deadStock.totalDeadStockCapital)} across ${vel.deadStock.deadSkuCount} inactive SKUs',
                                style: AppText.h2.copyWith(color: AppColors.ink),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: AppSpacing.sm),

                  Row(
                    children: [
                      Expanded(
                        child: StatCard(
                          label: 'TOTAL SKUS',
                          value: '${vel.totalSkus}',
                          note: 'A:${vel.abcCounts['A'] ?? 0} · B:${vel.abcCounts['B'] ?? 0} · C:${vel.abcCounts['C'] ?? 0}',
                        ),
                      ),
                      const SizedBox(width: AppSpacing.sm),
                      Expanded(
                        child: StatCard(
                          label: 'REORDER QUEUE',
                          value: '${vel.reorderRecommendations.length}',
                          note: '30d rev ${currency.format(vel.totalRevenue)}',
                          accentColor: AppColors.accent,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: AppSpacing.md),

                  TextField(
                    onChanged: (v) => setState(() => _search = v.trim().toLowerCase()),
                    decoration: const InputDecoration(
                      hintText: 'Search item, SKU, or category',
                      prefixIcon: Icon(Icons.search, color: AppColors.faint),
                    ),
                  ),
                  const SizedBox(height: AppSpacing.sm),

                  SingleChildScrollView(
                    scrollDirection: Axis.horizontal,
                    child: Row(
                      children: [
                        for (final chip in const [
                          ('all', 'All SKUs'),
                          ('fast', 'Fast'),
                          ('medium', 'Medium'),
                          ('intermittent', 'Intermittent'),
                          ('reorder', 'Reorder Risk'),
                          ('dead', 'Dead Stock'),
                        ])
                          Padding(
                            padding: const EdgeInsets.only(right: AppSpacing.sm),
                            child: ChoiceChip(
                              label: Text(chip.$2),
                              selected: _filter == chip.$1,
                              onSelected: (_) => setState(() => _filter = chip.$1),
                            ),
                          ),
                      ],
                    ),
                  ),
                  const SizedBox(height: AppSpacing.md),

                  if (filtered.isEmpty)
                    Padding(
                      padding: const EdgeInsets.all(AppSpacing.lg),
                      child: Text(
                        'No SKUs match your search or velocity filter.',
                        style: AppText.bodyMuted,
                        textAlign: TextAlign.center,
                      ),
                    )
                  else
                    ...filtered.map((item) => _InventoryCard(
                          item: item,
                          currency: currency,
                          isDead: deadSkus.contains(item.sku),
                          needsReorder: reorderSkus.contains(item.sku) || item.stock <= item.reorderLevel,
                          drafting: _draftingSku == item.sku,
                          onDraftPo: () => _draftRestockPo(item),
                        )),
                ],
              );
            },
          ),
        ),
      ),
    );
  }
}

class _InventoryCard extends StatelessWidget {
  final VelocityItem item;
  final NumberFormat currency;
  final bool isDead;
  final bool needsReorder;
  final bool drafting;
  final VoidCallback onDraftPo;

  const _InventoryCard({
    required this.item,
    required this.currency,
    required this.isDead,
    required this.needsReorder,
    required this.drafting,
    required this.onDraftPo,
  });

  @override
  Widget build(BuildContext context) {
    final abcBg = item.abcClass == 'A'
        ? AppColors.primarySoft
        : (item.abcClass == 'B' ? AppColors.accentSoft : AppColors.background);
    final abcFg = item.abcClass == 'A'
        ? AppColors.primaryDark
        : (item.abcClass == 'B' ? const Color(0xFF8A5A16) : AppColors.muted);

    final dosText = item.daysOfStock >= 900 ? '>90d' : '~${item.daysOfStock.toStringAsFixed(1)}d';

    return Container(
      margin: const EdgeInsets.only(bottom: AppSpacing.sm),
      padding: const EdgeInsets.all(AppSpacing.md),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(AppRadius.md),
        border: Border.all(color: isDead ? AppColors.danger.withValues(alpha: 0.4) : AppColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(item.name, style: AppText.body.copyWith(fontWeight: FontWeight.w700)),
              ),
              StatusPill(text: 'ABC ${item.abcClass}', background: abcBg, foreground: abcFg),
            ],
          ),
          const SizedBox(height: 6),
          Wrap(
            spacing: 6,
            runSpacing: 6,
            children: [
              StatusPill(
                text: 'EWMA ${item.ewmaDailyVelocity.toStringAsFixed(2)}/d',
                background: AppColors.background,
                foreground: AppColors.ink,
              ),
              StatusPill(
                text: 'Cover $dosText',
                background: needsReorder ? AppColors.dangerSoft : AppColors.successSoft,
                foreground: needsReorder ? AppColors.danger : AppColors.success,
              ),
              if (item.stockoutEta != null)
                StatusPill(
                  text: 'ETA ${item.stockoutEta}',
                  background: AppColors.accentSoft,
                  foreground: const Color(0xFF8A5A16),
                ),
            ],
          ),
          const SizedBox(height: 8),
          Row(
            children: [
              Expanded(
                child: Text(
                  'Stock: ${item.stock} · Cost ${currency.format(item.cost)} · MRP ${currency.format(item.price)}',
                  style: AppText.bodyMuted.copyWith(fontSize: 12.5),
                ),
              ),
              if (needsReorder)
                FilledButton.tonalIcon(
                  onPressed: drafting ? null : onDraftPo,
                  icon: const Icon(Icons.receipt_long_outlined, size: 16),
                  label: Text(drafting ? 'Drafting...' : 'Restock PO'),
                ),
            ],
          ),
        ],
      ),
    );
  }
}
