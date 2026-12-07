import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../config/app_config.dart';
import '../state/providers.dart';
import '../theme/app_theme.dart';
import '../widgets/stat_card.dart';
import 'copilot_chat_screen.dart';
import 'inventory_screen.dart';
import 'pos_checkout_screen.dart';
import 'scan_sale_screen.dart';
import 'sourcing_screen.dart';
import 'voice_capture_screen.dart';

class HomeScreen extends ConsumerWidget {
  final ValueChanged<int>? onNavigateTab;

  const HomeScreen({super.key, this.onNavigateTab});

  Future<void> _refreshAll(WidgetRef ref) async {
    ref.invalidate(dashboardSummaryProvider);
    ref.invalidate(inventoryVelocityProvider);
    ref.invalidate(scoreProvider);
    ref.invalidate(productsProvider);
    ref.invalidate(customersProvider);
    try {
      await ref.read(dashboardSummaryProvider.future);
    } catch (_) {}
  }

  Future<void> _showServerDialog(BuildContext context, WidgetRef ref) async {
    final current = ref.read(serverUrlProvider);
    final saved = await showDialog<String>(
      context: context,
      builder: (_) => _ServerUrlDialog(initialUrl: current),
    );
    if (saved == null || !context.mounted) return;
    AppConfig.setRuntimeBaseUrl(saved);
    ref.read(serverUrlProvider.notifier).state = AppConfig.apiBaseUrl;
    _refreshAll(ref);
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final currency = NumberFormat.currency(locale: 'en_IN', symbol: '₹', decimalDigits: 0);
    final summaryAsync = ref.watch(dashboardSummaryProvider);
    final velocityAsync = ref.watch(inventoryVelocityProvider);
    final scoreAsync = ref.watch(scoreProvider);

    return Scaffold(
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: () => _refreshAll(ref),
          child: ListView(
            padding: const EdgeInsets.fromLTRB(AppSpacing.md, AppSpacing.md, AppSpacing.md, AppSpacing.xxl),
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Wrap(
                          spacing: 8,
                          runSpacing: 4,
                          crossAxisAlignment: WrapCrossAlignment.center,
                          children: [
                            Text('Namaste, Dukaandar', style: AppText.bodyMuted),
                            if (AppConfig.demoMode)
                              const StatusPill(
                                text: 'DEMO MODE',
                                background: AppColors.accentSoft,
                                foreground: Color(0xFF8A5A16),
                              ),
                          ],
                        ),
                        const SizedBox(height: 2),
                        Text('Kirana OS Counter', style: AppText.h1),
                      ],
                    ),
                  ),
                  IconButton(
                    tooltip: 'Server URL',
                    onPressed: () => _showServerDialog(context, ref),
                    icon: const Icon(Icons.dns_outlined, color: AppColors.primary),
                  ),
                  IconButton(
                    tooltip: 'Barcode Scan',
                    onPressed: () => Navigator.of(context).push(
                      MaterialPageRoute(builder: (_) => const ScanSaleScreen()),
                    ),
                    icon: const Icon(Icons.qr_code_scanner_rounded, color: AppColors.primary),
                  ),
                ],
              ),
              const SizedBox(height: AppSpacing.md),

              // Voice Billing CTA Card
              GestureDetector(
                onTap: () => Navigator.of(context).push(
                  MaterialPageRoute(builder: (_) => const VoiceCaptureScreen()),
                ),
                child: Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(AppSpacing.lg),
                  decoration: BoxDecoration(
                    color: AppColors.primary,
                    borderRadius: BorderRadius.circular(AppRadius.lg),
                  ),
                  child: Row(
                    children: [
                      Container(
                        width: 52,
                        height: 52,
                        decoration: BoxDecoration(
                          color: AppColors.accent,
                          borderRadius: BorderRadius.circular(16),
                        ),
                        child: const Icon(Icons.mic_rounded, color: AppColors.primaryDark, size: 28),
                      ),
                      const SizedBox(width: AppSpacing.md),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text('Bolo aur bill banao', style: AppText.h2.copyWith(color: Colors.white)),
                            const SizedBox(height: 2),
                            Text(
                              'Speak Hinglish items, qty & customer khata',
                              style: AppText.bodyMuted.copyWith(color: Colors.white70),
                            ),
                          ],
                        ),
                      ),
                      const Icon(Icons.chevron_right, color: Colors.white70),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: AppSpacing.sm),

              // One-tap Daily Brief & POS Quick Actions
              Row(
                children: [
                  Expanded(
                    child: ElevatedButton.icon(
                      style: ElevatedButton.styleFrom(minimumSize: const Size.fromHeight(48)),
                      onPressed: () {
                        ref.read(copilotProvider.notifier).ask(
                              'aaj ka poora dukaan brief do - stock, udhaar aur score',
                            );
                        if (onNavigateTab != null) {
                          onNavigateTab!(3);
                        } else {
                          Navigator.of(context).push(
                            MaterialPageRoute(builder: (_) => const CopilotChatScreen()),
                          );
                        }
                      },
                      icon: const Icon(Icons.auto_awesome, size: 18),
                      label: const Text('Daily Brief'),
                    ),
                  ),
                  const SizedBox(width: AppSpacing.sm),
                  Expanded(
                    child: OutlinedButton.icon(
                      style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(48)),
                      onPressed: () {
                        if (onNavigateTab != null) {
                          onNavigateTab!(1);
                        } else {
                          Navigator.of(context).push(
                            MaterialPageRoute(builder: (_) => const PosCheckoutScreen()),
                          );
                        }
                      },
                      icon: const Icon(Icons.shopping_cart_outlined, size: 18),
                      label: const Text('POS Cart'),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: AppSpacing.sm),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton.icon(
                      style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(44)),
                      onPressed: () => Navigator.of(context).push(
                        MaterialPageRoute(builder: (_) => const InventoryScreen()),
                      ),
                      icon: const Icon(Icons.inventory_2_outlined, size: 18),
                      label: const Text('Inventory & ABC'),
                    ),
                  ),
                  const SizedBox(width: AppSpacing.sm),
                  Expanded(
                    child: OutlinedButton.icon(
                      style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(44)),
                      onPressed: () => Navigator.of(context).push(
                        MaterialPageRoute(builder: (_) => const SourcingScreen()),
                      ),
                      icon: const Icon(Icons.local_shipping_outlined, size: 18),
                      label: const Text('Sourcing · ONDC'),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: AppSpacing.lg),

              // Live KPIs from /dashboard/summary
              summaryAsync.when(
                loading: () => const Center(child: Padding(padding: EdgeInsets.all(24), child: CircularProgressIndicator())),
                error: (err, _) => _ErrorBanner(
                  message: 'Could not load KPIs (${ref.watch(serverUrlProvider)}): $err',
                  onRetry: () => ref.invalidate(dashboardSummaryProvider),
                  onConfigureServer: () => _showServerDialog(context, ref),
                ),
                data: (summary) => GridView.count(
                  crossAxisCount: 2,
                  shrinkWrap: true,
                  physics: const NeverScrollableScrollPhysics(),
                  mainAxisSpacing: AppSpacing.sm,
                  crossAxisSpacing: AppSpacing.sm,
                  childAspectRatio: 1.45,
                  children: [
                    StatCard(
                      label: "AAJ KI BIKRI",
                      value: currency.format(summary.salesTodayTotal),
                      note: '${summary.salesTodayCount} bills today',
                      icon: Icons.payments_outlined,
                    ),
                    StatCard(
                      label: 'UDHAAR OUTSTANDING',
                      value: currency.format(summary.udhaarOutstanding),
                      note: '${summary.overdueCustomersCount} overdue 30+d',
                      icon: Icons.menu_book_outlined,
                      accentColor: summary.overdueCustomersCount > 0 ? AppColors.danger : AppColors.primary,
                    ),
                    StatCard(
                      label: 'LOW STOCK ALERTS',
                      value: '${summary.lowStockCount}',
                      note: 'Across ${summary.productCount} SKUs',
                      icon: Icons.warning_amber_rounded,
                      accentColor: summary.lowStockCount > 0 ? AppColors.accent : AppColors.success,
                    ),
                    scoreAsync.when(
                      loading: () => const StatCard(label: 'DUKAAN SCORE', value: '...', note: 'Loading'),
                      error: (_, __) => const StatCard(label: 'DUKAAN SCORE', value: '-', note: 'Unavailable'),
                      data: (sc) => GestureDetector(
                        onTap: () => onNavigateTab?.call(4),
                        child: StatCard(
                          label: 'DUKAAN SCORE',
                          value: '${sc.score}/900',
                          note: '${sc.band} · Tap for plan',
                          icon: Icons.verified_outlined,
                          accentColor: AppColors.success,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: AppSpacing.lg),

              SectionHeader(
                title: 'Top Stockout Risks',
                actionLabel: 'All SKUs',
                onAction: () => Navigator.of(context).push(
                  MaterialPageRoute(builder: (_) => const InventoryScreen()),
                ),
              ),
              const SizedBox(height: AppSpacing.sm),

              velocityAsync.when(
                loading: () => const LinearProgressIndicator(),
                error: (err, _) => _ErrorBanner(
                  message: 'Could not load stock velocity: $err',
                  onRetry: () => ref.invalidate(inventoryVelocityProvider),
                ),
                data: (vel) {
                  final risks = vel.reorderRecommendations;
                  if (risks.isEmpty) {
                    return Container(
                      padding: const EdgeInsets.all(AppSpacing.md),
                      decoration: BoxDecoration(
                        color: AppColors.surface,
                        borderRadius: BorderRadius.circular(AppRadius.md),
                        border: Border.all(color: AppColors.border),
                      ),
                      child: Text('Sab maal stocked hai! No urgent stockouts.', style: AppText.bodyMuted),
                    );
                  }
                  return Column(
                    children: risks.take(4).map((item) {
                      final isCritical = item.urgency == 'critical' || item.stock == 0;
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
                                  Text(item.name, style: AppText.body.copyWith(fontWeight: FontWeight.w700)),
                                  const SizedBox(height: 2),
                                  Text(
                                    'Stock: ${item.stock} · ~${item.daysOfStock.toStringAsFixed(1)}d left · Class ${item.abcClass}',
                                    style: AppText.bodyMuted.copyWith(fontSize: 12.5),
                                  ),
                                ],
                              ),
                            ),
                            StatusPill(
                              text: isCritical ? 'Critical' : 'Reorder ${item.suggestedReorderQty ?? ""}',
                              background: isCritical ? AppColors.dangerSoft : AppColors.accentSoft,
                              foreground: isCritical ? AppColors.danger : const Color(0xFF8A5A16),
                            ),
                          ],
                        ),
                      );
                    }).toList(),
                  );
                },
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _ErrorBanner extends StatelessWidget {
  final String message;
  final VoidCallback onRetry;
  final VoidCallback? onConfigureServer;
  const _ErrorBanner({required this.message, required this.onRetry, this.onConfigureServer});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(AppSpacing.md),
      decoration: BoxDecoration(
        color: AppColors.dangerSoft,
        borderRadius: BorderRadius.circular(AppRadius.md),
      ),
      child: Row(
        children: [
          Expanded(child: Text(message, style: AppText.body.copyWith(color: AppColors.danger))),
          if (onConfigureServer != null)
            TextButton(onPressed: onConfigureServer, child: const Text('Server IP')),
          TextButton(onPressed: onRetry, child: const Text('Retry')),
        ],
      ),
    );
  }
}

class _ServerUrlDialog extends StatefulWidget {
  final String initialUrl;
  const _ServerUrlDialog({required this.initialUrl});

  @override
  State<_ServerUrlDialog> createState() => _ServerUrlDialogState();
}

class _ServerUrlDialogState extends State<_ServerUrlDialog> {
  late final TextEditingController _ctrl;

  @override
  void initState() {
    super.initState();
    _ctrl = TextEditingController(text: widget.initialUrl);
  }

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  void _save() {
    var raw = _ctrl.text.trim();
    if (raw.isNotEmpty && !raw.startsWith('http://') && !raw.startsWith('https://')) {
      raw = 'http://$raw';
    }
    FocusManager.instance.primaryFocus?.unfocus();
    Navigator.of(context).pop(raw);
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Backend Server URL'),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            'Enter your PC Wi-Fi/hotspot URL (from ipconfig) or use 127.0.0.1:8001 over USB adb reverse.',
            style: AppText.bodyMuted.copyWith(fontSize: 12),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _ctrl,
            keyboardType: TextInputType.url,
            textInputAction: TextInputAction.done,
            onSubmitted: (_) => _save(),
            decoration: const InputDecoration(
              labelText: 'Server URL',
              hintText: 'http://10.64.139.74:8001',
            ),
          ),
          const SizedBox(height: 10),
          Wrap(
            spacing: 8,
            runSpacing: 6,
            children: [
              ActionChip(
                label: const Text('USB (127.0.0.1:8001)'),
                onPressed: () => _ctrl.text = 'http://127.0.0.1:8001',
              ),
              ActionChip(
                label: const Text('Build Default'),
                onPressed: () => _ctrl.text = AppConfig.defaultApiBaseUrl,
              ),
            ],
          ),
        ],
      ),
      actions: [
        TextButton(
          onPressed: () {
            FocusManager.instance.primaryFocus?.unfocus();
            Navigator.of(context).pop();
          },
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _save,
          child: const Text('Save & Connect'),
        ),
      ],
    );
  }
}
