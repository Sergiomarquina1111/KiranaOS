import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:url_launcher/url_launcher.dart';

import '../models/models.dart';
import '../state/providers.dart';
import '../theme/app_theme.dart';
import '../widgets/stat_card.dart';

class UdhaarCustomerDetailScreen extends ConsumerStatefulWidget {
  final String customerId;
  final UdhaarCustomer? initialCustomer;

  const UdhaarCustomerDetailScreen({
    super.key,
    required this.customerId,
    this.initialCustomer,
  });

  @override
  ConsumerState<UdhaarCustomerDetailScreen> createState() => _UdhaarCustomerDetailScreenState();
}

class _UdhaarCustomerDetailScreenState extends ConsumerState<UdhaarCustomerDetailScreen> {
  bool _busy = false;
  String? _statusMsg;

  Future<void> _showSettlementSheet(UdhaarCustomer customer) async {
    final amtCtrl = TextEditingController(
      text: customer.balance > 0 ? customer.balance.toStringAsFixed(0) : '0',
    );
    final noteCtrl = TextEditingController(text: 'UPI / Cash partial recovery');

    await showModalBottomSheet(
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
            Text('Record Settlement · ${customer.name}', style: AppText.h2),
            const SizedBox(height: AppSpacing.md),
            TextField(
              controller: amtCtrl,
              keyboardType: const TextInputType.numberWithOptions(decimal: true),
              decoration: InputDecoration(labelText: 'Amount (Max ₹${customer.balance.toStringAsFixed(0)})'),
            ),
            const SizedBox(height: AppSpacing.sm),
            TextField(controller: noteCtrl, decoration: const InputDecoration(labelText: 'Payment note')),
            const SizedBox(height: AppSpacing.md),
            SizedBox(
              width: double.infinity,
              child: ElevatedButton(
                style: ElevatedButton.styleFrom(minimumSize: const Size.fromHeight(48)),
                onPressed: () async {
                  final amt = double.tryParse(amtCtrl.text.trim()) ?? 0;
                  if (amt <= 0) return;
                  Navigator.pop(ctx);
                  await _submitSettlement(customer.id, amt, noteCtrl.text.trim());
                },
                child: const Text('Save Settlement'),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _submitSettlement(String cid, double amount, String note) async {
    setState(() {
      _busy = true;
      _statusMsg = null;
    });
    try {
      final res = await ref.read(kiranaRepositoryProvider).settleUdhaar(
            customerId: cid,
            amount: amount,
            note: note,
          );
      ref.invalidate(customerDetailProvider(cid));
      ref.invalidate(customersProvider);
      ref.invalidate(dashboardSummaryProvider);
      ref.invalidate(scoreProvider);
      if (mounted) {
        setState(() {
          _busy = false;
          _statusMsg = 'Recorded ₹${amount.toStringAsFixed(0)}. New balance: ₹${res['new_balance']}';
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _busy = false;
          _statusMsg = 'Error: $e';
        });
      }
    }
  }

  Future<void> _draftAndSendWhatsApp(UdhaarCustomer customer) async {
    setState(() {
      _busy = true;
      _statusMsg = null;
    });
    try {
      final repo = ref.read(kiranaRepositoryProvider);
      final run = await repo.sendAgentChat('Draft a polite WhatsApp reminder for ${customer.name}');
      ActionCard? card;
      for (final c in run.actionCards) {
        if (c.actionType == 'send_whatsapp_reminder') {
          card = c;
          break;
        }
      }
      if (!mounted) return;
      setState(() => _busy = false);

      final initialMsg = card?.payload['message']?.toString() ??
          'Namaste ${customer.name} ji, aapka Rs ${customer.balance.toStringAsFixed(0)} udhaar pending hai.';
      final editCtrl = TextEditingController(text: initialMsg);

      await showDialog(
        context: context,
        builder: (ctx) => AlertDialog(
          title: const Text('Edit WhatsApp Reminder'),
          content: TextField(
            controller: editCtrl,
            maxLines: 5,
            decoration: const InputDecoration(labelText: 'Message (edit before sending)'),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Cancel')),
            ElevatedButton(
              onPressed: () async {
                final text = editCtrl.text.trim();
                Navigator.pop(ctx);
                if (card != null) {
                  await repo.confirmAction(
                    actionId: card.actionId,
                    confirmationToken: card.confirmationToken,
                  );
                }
                final phone = customer.phone.replaceAll(RegExp(r'[^0-9]'), '');
                final uri = Uri.parse(
                  phone.isNotEmpty
                      ? 'https://wa.me/$phone?text=${Uri.encodeComponent(text)}'
                      : 'https://wa.me/?text=${Uri.encodeComponent(text)}',
                );
                await launchUrl(uri, mode: LaunchMode.externalApplication);
                if (mounted) {
                  setState(() => _statusMsg = 'WhatsApp reminder confirmed & opened.');
                }
              },
              child: const Text('Confirm & Open WhatsApp'),
            ),
          ],
        ),
      );
    } catch (e) {
      if (mounted) {
        setState(() {
          _busy = false;
          _statusMsg = 'Reminder draft failed: $e';
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final currency = NumberFormat.currency(locale: 'en_IN', symbol: '₹', decimalDigits: 0);
    final detailAsync = ref.watch(customerDetailProvider(widget.customerId));

    return detailAsync.when(
      loading: () => Scaffold(
        appBar: AppBar(title: Text(widget.initialCustomer?.name ?? 'Customer')),
        body: const Center(child: CircularProgressIndicator()),
      ),
      error: (e, _) => Scaffold(
        appBar: AppBar(title: const Text('Customer')),
        body: Center(child: Text('Error: $e')),
      ),
      data: (customer) => Scaffold(
        appBar: AppBar(title: Text(customer.name)),
        body: SafeArea(
          child: RefreshIndicator(
            onRefresh: () async => ref.invalidate(customerDetailProvider(widget.customerId)),
            child: ListView(
              padding: const EdgeInsets.fromLTRB(AppSpacing.md, 0, AppSpacing.md, AppSpacing.xxl),
              children: [
                if (_statusMsg != null)
                  Container(
                    margin: const EdgeInsets.only(bottom: AppSpacing.sm),
                    padding: const EdgeInsets.all(AppSpacing.md),
                    decoration: BoxDecoration(
                      color: AppColors.primarySoft,
                      borderRadius: BorderRadius.circular(AppRadius.md),
                    ),
                    child: Text(_statusMsg!, style: AppText.body),
                  ),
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
                      Text(currency.format(customer.balance), style: AppText.figureLg),
                      const SizedBox(height: 6),
                      Row(
                        children: [
                          const Icon(Icons.phone_outlined, size: 14, color: AppColors.muted),
                          const SizedBox(width: 4),
                          Text(customer.phone, style: AppText.bodyMuted),
                          const Spacer(),
                          StatusPill(
                            text: customer.agingBucket,
                            background: customer.isOverdue ? AppColors.dangerSoft : AppColors.successSoft,
                            foreground: customer.isOverdue ? AppColors.danger : AppColors.success,
                          ),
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
                        style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(48)),
                        onPressed: _busy ? null : () => _draftAndSendWhatsApp(customer),
                        icon: const Icon(Icons.chat_bubble_outline, size: 18),
                        label: const Text('WhatsApp Draft'),
                      ),
                    ),
                    const SizedBox(width: AppSpacing.sm),
                    Expanded(
                      child: ElevatedButton.icon(
                        style: ElevatedButton.styleFrom(minimumSize: const Size.fromHeight(48)),
                        onPressed: _busy || customer.balance <= 0 ? null : () => _showSettlementSheet(customer),
                        icon: const Icon(Icons.check_circle_outline, size: 18),
                        label: const Text('Settle Part/Full'),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: AppSpacing.lg),
                const SectionHeader(title: 'Ledger History'),
                const SizedBox(height: AppSpacing.sm),
                if (customer.entries.isEmpty)
                  Text('No ledger entries recorded yet.', style: AppText.bodyMuted)
                else
                  ...customer.entries.map((entry) => Container(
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
                                  Text(entry.note, style: AppText.body),
                                  Text(
                                    DateFormat('dd MMM yyyy, hh:mm a').format(entry.date.toLocal()),
                                    style: AppText.bodyMuted.copyWith(fontSize: 12),
                                  ),
                                ],
                              ),
                            ),
                            Text(
                              '${entry.isPayment ? "-" : "+"}${currency.format(entry.amount)}',
                              style: AppText.h2.copyWith(
                                color: entry.isPayment ? AppColors.success : AppColors.danger,
                              ),
                            ),
                          ],
                        ),
                      )),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
