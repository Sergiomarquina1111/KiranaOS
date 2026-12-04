import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../theme/app_theme.dart';
import '../data/mock_data.dart';
import '../models/models.dart';
import '../widgets/stat_card.dart';
import 'udhaar_customer_detail_screen.dart';

class UdhaarScreen extends StatefulWidget {
  const UdhaarScreen({super.key});

  @override
  State<UdhaarScreen> createState() => _UdhaarScreenState();
}

class _UdhaarScreenState extends State<UdhaarScreen> {
  String _query = '';

  @override
  Widget build(BuildContext context) {
    final currency = NumberFormat.currency(locale: 'en_IN', symbol: '₹', decimalDigits: 0);
    final filtered = MockData.udhaarCustomers
        .where((c) => c.name.toLowerCase().contains(_query.toLowerCase()))
        .toList()
      ..sort((a, b) => b.daysOutstanding.compareTo(a.daysOutstanding));

    return Scaffold(
      appBar: AppBar(title: const Text('Udhaar ledger')),
      floatingActionButton: FloatingActionButton.extended(
        backgroundColor: AppColors.primary,
        onPressed: () => _showAddEntrySheet(context),
        icon: const Icon(Icons.add),
        label: const Text('New entry'),
      ),
      body: SafeArea(
        child: ListView(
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
                  Text(currency.format(MockData.totalUdhaarOutstanding), style: AppText.figureLg.copyWith(color: Colors.white)),
                  const SizedBox(height: 4),
                  Text(
                    '${MockData.udhaarCustomers.length} customer accounts · ${MockData.udhaarCustomers.where((c) => c.isOverdue).length} overdue past 30 days',
                    style: AppText.bodyMuted.copyWith(color: Colors.white70),
                  ),
                ],
              ),
            ),
            const SizedBox(height: AppSpacing.md),
            TextField(
              onChanged: (v) => setState(() => _query = v),
              decoration: const InputDecoration(
                hintText: 'Search customer name',
                prefixIcon: Icon(Icons.search, color: AppColors.faint),
              ),
            ),
            const SizedBox(height: AppSpacing.md),
            const SectionHeader(title: 'Accounts'),
            const SizedBox(height: AppSpacing.sm),
            ...filtered.map((c) => _CustomerTile(
                  customer: c,
                  currency: currency,
                  onTap: () => Navigator.of(context).push(
                    MaterialPageRoute(builder: (_) => UdhaarCustomerDetailScreen(customer: c)),
                  ),
                )),
          ],
        ),
      ),
    );
  }

  void _showAddEntrySheet(BuildContext context) {
    showModalBottomSheet(
      context: context,
      backgroundColor: AppColors.background,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(20))),
      builder: (context) {
        return Padding(
          padding: EdgeInsets.only(
            left: AppSpacing.lg,
            right: AppSpacing.lg,
            top: AppSpacing.lg,
            bottom: MediaQuery.of(context).viewInsets.bottom + AppSpacing.lg,
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text('New Udhaar entry', style: AppText.h1),
              const SizedBox(height: AppSpacing.md),
              const TextField(decoration: InputDecoration(hintText: 'Customer name')),
              const SizedBox(height: AppSpacing.sm),
              const TextField(
                decoration: InputDecoration(hintText: 'Amount'),
                keyboardType: TextInputType.number,
              ),
              const SizedBox(height: AppSpacing.sm),
              const TextField(decoration: InputDecoration(hintText: 'Note (optional)')),
              const SizedBox(height: AppSpacing.md),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton.icon(
                      onPressed: () {},
                      icon: const Icon(Icons.mic_none_rounded, size: 18),
                      label: const Text('Speak instead'),
                    ),
                  ),
                  const SizedBox(width: AppSpacing.sm),
                  Expanded(
                    child: ElevatedButton(
                      onPressed: () => Navigator.pop(context),
                      child: const Text('Save entry'),
                    ),
                  ),
                ],
              ),
            ],
          ),
        );
      },
    );
  }
}

class _CustomerTile extends StatelessWidget {
  final UdhaarCustomer customer;
  final NumberFormat currency;
  final VoidCallback onTap;

  const _CustomerTile({required this.customer, required this.currency, required this.onTap});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: AppSpacing.sm),
      child: Material(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(AppRadius.md),
        child: InkWell(
          borderRadius: BorderRadius.circular(AppRadius.md),
          onTap: onTap,
          child: Container(
            padding: const EdgeInsets.all(AppSpacing.md),
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(AppRadius.md),
              border: Border.all(color: AppColors.border),
            ),
            child: Row(
              children: [
                CircleAvatar(
                  radius: 20,
                  backgroundColor: AppColors.primarySoft,
                  child: Text(
                    customer.name.substring(0, 1),
                    style: AppText.body.copyWith(color: AppColors.primary, fontWeight: FontWeight.w700),
                  ),
                ),
                const SizedBox(width: AppSpacing.sm),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(customer.name, style: AppText.body.copyWith(fontWeight: FontWeight.w700)),
                      const SizedBox(height: 2),
                      Text('${customer.daysOutstanding} days outstanding', style: AppText.bodyMuted.copyWith(fontSize: 12.5)),
                    ],
                  ),
                ),
                Column(
                  crossAxisAlignment: CrossAxisAlignment.end,
                  children: [
                    Text(currency.format(customer.outstanding), style: AppText.body.copyWith(fontWeight: FontWeight.w700)),
                    const SizedBox(height: 4),
                    if (customer.isOverdue)
                      const StatusPill(text: 'Overdue', background: AppColors.dangerSoft, foreground: AppColors.danger)
                    else
                      const StatusPill(text: 'On track', background: AppColors.successSoft, foreground: AppColors.success),
                  ],
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
