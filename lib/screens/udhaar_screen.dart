import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../models/models.dart';
import '../state/providers.dart';
import '../theme/app_theme.dart';
import '../widgets/stat_card.dart';
import 'udhaar_customer_detail_screen.dart';

class UdhaarScreen extends ConsumerStatefulWidget {
  const UdhaarScreen({super.key});

  @override
  ConsumerState<UdhaarScreen> createState() => _UdhaarScreenState();
}

class _UdhaarScreenState extends ConsumerState<UdhaarScreen> {
  String _query = '';
  String _bucketFilter = 'all'; // all | 0-7d | 8-30d | 30+d

  @override
  Widget build(BuildContext context) {
    final currency = NumberFormat.currency(locale: 'en_IN', symbol: '₹', decimalDigits: 0);
    final customersAsync = ref.watch(customersProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Udhaar Khata')),
      floatingActionButton: FloatingActionButton.extended(
        backgroundColor: AppColors.primary,
        onPressed: () => _showAddCustomerDialog(context),
        icon: const Icon(Icons.person_add_alt_1),
        label: const Text('New Customer'),
      ),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: () async => ref.invalidate(customersProvider),
          child: customersAsync.when(
            loading: () => const Center(child: CircularProgressIndicator()),
            error: (e, _) => ListView(
              padding: const EdgeInsets.all(AppSpacing.lg),
              children: [
                Text('Failed to load Udhaar accounts: $e', style: const TextStyle(color: AppColors.danger)),
                const SizedBox(height: AppSpacing.sm),
                ElevatedButton(onPressed: () => ref.invalidate(customersProvider), child: const Text('Retry')),
              ],
            ),
            data: (customers) {
              final totalOut = customers.fold<double>(0, (s, c) => s + c.balance);
              final overdue30 = customers.where((c) => c.daysOutstanding > 30 && c.balance > 0).length;

              final filtered = customers.where((c) {
                final matchQuery = c.name.toLowerCase().contains(_query.toLowerCase());
                final matchBucket = _bucketFilter == 'all' || c.agingBucket == _bucketFilter;
                return matchQuery && matchBucket;
              }).toList()
                ..sort((a, b) => b.daysOutstanding.compareTo(a.daysOutstanding));

              return ListView(
                padding: const EdgeInsets.fromLTRB(AppSpacing.md, 0, AppSpacing.md, AppSpacing.xxl),
                children: [
                  Container(
                    width: double.infinity,
                    padding: const EdgeInsets.all(AppSpacing.lg),
                    decoration: BoxDecoration(
                      color: AppColors.primary,
                      borderRadius: BorderRadius.circular(AppRadius.lg),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text('TOTAL OUTSTANDING', style: AppText.label.copyWith(color: Colors.white70)),
                        const SizedBox(height: 6),
                        Text(currency.format(totalOut), style: AppText.figureLg.copyWith(color: Colors.white)),
                        const SizedBox(height: 4),
                        Text(
                          '${customers.length} accounts · $overdue30 overdue 30+ days',
                          style: AppText.bodyMuted.copyWith(color: Colors.white70),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: AppSpacing.md),

                  SingleChildScrollView(
                    scrollDirection: Axis.horizontal,
                    child: Row(
                      children: [
                        for (final entry in const [
                          ('all', 'All'),
                          ('0-7d', '0-7d'),
                          ('8-30d', '8-30d'),
                          ('30+d', '30+d Overdue'),
                        ])
                          Padding(
                            padding: const EdgeInsets.only(right: AppSpacing.sm),
                            child: ChoiceChip(
                              label: Text(entry.$2),
                              selected: _bucketFilter == entry.$1,
                              onSelected: (_) => setState(() => _bucketFilter = entry.$1),
                            ),
                          ),
                      ],
                    ),
                  ),
                  const SizedBox(height: AppSpacing.sm),

                  TextField(
                    onChanged: (v) => setState(() => _query = v),
                    decoration: const InputDecoration(
                      hintText: 'Search customer name',
                      prefixIcon: Icon(Icons.search, color: AppColors.faint),
                    ),
                  ),
                  const SizedBox(height: AppSpacing.md),

                  if (filtered.isEmpty)
                    Center(
                      child: Padding(
                        padding: const EdgeInsets.all(AppSpacing.lg),
                        child: Text('No customers match filter.', style: AppText.bodyMuted),
                      ),
                    )
                  else
                    ...filtered.map((c) => _CustomerRow(
                          customer: c,
                          currency: currency,
                          onTap: () => Navigator.of(context).push(
                            MaterialPageRoute(
                              builder: (_) => UdhaarCustomerDetailScreen(customerId: c.id, initialCustomer: c),
                            ),
                          ),
                        )),
                ],
              );
            },
          ),
        ),
      ),
    );
  }

  void _showAddCustomerDialog(BuildContext context) {
    final nameCtrl = TextEditingController();
    final phoneCtrl = TextEditingController();
    final limitCtrl = TextEditingController(text: '5000');

    showModalBottomSheet(
      context: context,
      backgroundColor: AppColors.background,
      isScrollControlled: true,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(20))),
      builder: (ctx) => Padding(
        padding: EdgeInsets.only(
          left: AppSpacing.lg,
          right: AppSpacing.lg,
          top: AppSpacing.lg,
          bottom: MediaQuery.of(ctx).viewInsets.bottom + AppSpacing.lg,
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Add Udhaar Customer', style: AppText.h1),
            const SizedBox(height: AppSpacing.md),
            TextField(controller: nameCtrl, decoration: const InputDecoration(labelText: 'Customer Name')),
            const SizedBox(height: AppSpacing.sm),
            TextField(controller: phoneCtrl, keyboardType: TextInputType.phone, decoration: const InputDecoration(labelText: 'Phone (+91 ...)')),
            const SizedBox(height: AppSpacing.sm),
            TextField(controller: limitCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Credit Limit (₹)')),
            const SizedBox(height: AppSpacing.md),
            SizedBox(
              width: double.infinity,
              child: ElevatedButton(
                style: ElevatedButton.styleFrom(minimumSize: const Size.fromHeight(48)),
                onPressed: () async {
                  final name = nameCtrl.text.trim();
                  if (name.isEmpty) return;
                  await ref.read(kiranaRepositoryProvider).createCustomer(
                        name: name,
                        phone: phoneCtrl.text.trim(),
                        creditLimit: double.tryParse(limitCtrl.text) ?? 5000,
                      );
                  ref.invalidate(customersProvider);
                  if (ctx.mounted) Navigator.pop(ctx);
                },
                child: const Text('Save Account'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _CustomerRow extends StatelessWidget {
  final UdhaarCustomer customer;
  final NumberFormat currency;
  final VoidCallback onTap;

  const _CustomerRow({required this.customer, required this.currency, required this.onTap});

  @override
  Widget build(BuildContext context) {
    final bucket = customer.agingBucket;
    final bg = bucket == '30+d'
        ? AppColors.dangerSoft
        : (bucket == '8-30d' ? AppColors.accentSoft : AppColors.successSoft);
    final fg = bucket == '30+d'
        ? AppColors.danger
        : (bucket == '8-30d' ? const Color(0xFF8A5A16) : AppColors.success);

    return GestureDetector(
      onTap: onTap,
      child: Container(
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
                  Text(customer.name, style: AppText.body.copyWith(fontWeight: FontWeight.w700)),
                  const SizedBox(height: 2),
                  Text(
                    'Limit: ${currency.format(customer.creditLimit)} · ${customer.daysOutstanding}d pending',
                    style: AppText.bodyMuted.copyWith(fontSize: 12.5),
                  ),
                ],
              ),
            ),
            Column(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Text(currency.format(customer.balance), style: AppText.h2),
                const SizedBox(height: 4),
                StatusPill(text: bucket, background: bg, foreground: fg),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
