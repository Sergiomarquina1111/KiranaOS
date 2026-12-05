import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../models/models.dart';
import '../state/providers.dart';
import '../theme/app_theme.dart';
import '../widgets/stat_card.dart';

class PosCheckoutScreen extends ConsumerStatefulWidget {
  const PosCheckoutScreen({super.key});

  @override
  ConsumerState<PosCheckoutScreen> createState() => _PosCheckoutScreenState();
}

class _PosCheckoutScreenState extends ConsumerState<PosCheckoutScreen> {
  String _search = '';

  @override
  Widget build(BuildContext context) {
    final currency = NumberFormat.currency(locale: 'en_IN', symbol: '₹', decimalDigits: 0);
    final cart = ref.watch(cartProvider);
    final productsAsync = ref.watch(productsProvider);
    final customersAsync = ref.watch(customersProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('POS Cart & Checkout')),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: () async {
            ref.invalidate(productsProvider);
            ref.invalidate(customersProvider);
          },
          child: ListView(
            padding: const EdgeInsets.fromLTRB(AppSpacing.md, 0, AppSpacing.md, AppSpacing.xxl),
            children: [
              if (cart.lastCheckout != null)
                Container(
                  margin: const EdgeInsets.only(bottom: AppSpacing.md),
                  padding: const EdgeInsets.all(AppSpacing.md),
                  decoration: BoxDecoration(
                    color: AppColors.successSoft,
                    borderRadius: BorderRadius.circular(AppRadius.md),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Bill Confirmed (${cart.lastCheckout!.paymentMode.toUpperCase()})',
                        style: AppText.h2.copyWith(color: AppColors.primary),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        'Total: ${currency.format(cart.lastCheckout!.total)}'
                        '${cart.lastCheckout!.newUdhaarBalance != null ? " · New Udhaar: ${currency.format(cart.lastCheckout!.newUdhaarBalance)}" : ""}',
                        style: AppText.body,
                      ),
                    ],
                  ),
                ),

              if (cart.error != null)
                Container(
                  margin: const EdgeInsets.only(bottom: AppSpacing.md),
                  padding: const EdgeInsets.all(AppSpacing.md),
                  decoration: BoxDecoration(
                    color: AppColors.dangerSoft,
                    borderRadius: BorderRadius.circular(AppRadius.md),
                  ),
                  child: Text(cart.error!, style: AppText.body.copyWith(color: AppColors.danger)),
                ),

              // Active Cart Summary Card
              Container(
                padding: const EdgeInsets.all(AppSpacing.md),
                decoration: BoxDecoration(
                  color: AppColors.surface,
                  borderRadius: BorderRadius.circular(AppRadius.lg),
                  border: Border.all(color: AppColors.border),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text('CART (${cart.totalUnits} ITEMS)', style: AppText.label),
                        Text(currency.format(cart.total), style: AppText.figure),
                      ],
                    ),
                    const SizedBox(height: AppSpacing.sm),
                    if (cart.items.isEmpty)
                      Text('Tap any product below or use Voice Mic to add items.', style: AppText.bodyMuted)
                    else
                      ...cart.items.map(
                        (item) => Padding(
                          padding: const EdgeInsets.symmetric(vertical: 6),
                          child: Row(
                            children: [
                              Expanded(
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(item.name, style: AppText.body.copyWith(fontWeight: FontWeight.w600)),
                                    Text(
                                      '${currency.format(item.unitPrice)} x ${item.qty} = ${currency.format(item.lineTotal)}',
                                      style: AppText.bodyMuted.copyWith(fontSize: 12.5),
                                    ),
                                  ],
                                ),
                              ),
                              IconButton(
                                onPressed: () => ref.read(cartProvider.notifier).updateQty(item.sku, item.qty - 1),
                                icon: const Icon(Icons.remove_circle_outline),
                              ),
                              Text('${item.qty}', style: AppText.h2),
                              IconButton(
                                onPressed: () => ref.read(cartProvider.notifier).updateQty(item.sku, item.qty + 1),
                                icon: const Icon(Icons.add_circle_outline, color: AppColors.primary),
                              ),
                            ],
                          ),
                        ),
                      ),
                    const Divider(height: 24),
                    Text('PAYMENT MODE', style: AppText.label),
                    const SizedBox(height: AppSpacing.sm),
                    SegmentedButton<String>(
                      segments: const [
                        ButtonSegment(value: 'cash', label: Text('Cash'), icon: Icon(Icons.payments_outlined)),
                        ButtonSegment(value: 'upi', label: Text('UPI'), icon: Icon(Icons.qr_code)),
                        ButtonSegment(value: 'udhaar', label: Text('Udhaar'), icon: Icon(Icons.menu_book_outlined)),
                      ],
                      selected: {cart.paymentMode},
                      onSelectionChanged: (s) => ref.read(cartProvider.notifier).setPaymentMode(s.first),
                    ),
                    if (cart.paymentMode == 'udhaar') ...[
                      const SizedBox(height: AppSpacing.md),
                      customersAsync.when(
                        loading: () => const LinearProgressIndicator(),
                        error: (e, _) => Text('Error loading customers: $e'),
                        data: (custs) => DropdownButtonFormField<String>(
                          key: ValueKey(cart.customerId),
                          initialValue: custs.any((c) => c.id == cart.customerId) ? cart.customerId : null,
                          decoration: const InputDecoration(labelText: 'Select Udhaar customer'),
                          items: custs
                              .map(
                                (c) => DropdownMenuItem(
                                  value: c.id,
                                  child: Text(
                                    '${c.name} (Bal ${currency.format(c.balance)} / Limit ${currency.format(c.creditLimit)})',
                                    overflow: TextOverflow.ellipsis,
                                  ),
                                ),
                              )
                              .toList(),
                          onChanged: (v) => ref.read(cartProvider.notifier).setCustomer(v),
                        ),
                      ),
                    ],
                    const SizedBox(height: AppSpacing.md),
                    SizedBox(
                      width: double.infinity,
                      child: ElevatedButton(
                        style: ElevatedButton.styleFrom(minimumSize: const Size.fromHeight(52)),
                        onPressed: cart.submitting || cart.items.isEmpty
                            ? null
                            : () => ref.read(cartProvider.notifier).submitCheckout(),
                        child: Text(
                          cart.submitting ? 'Processing...' : 'Complete Sale · ${currency.format(cart.total)}',
                        ),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: AppSpacing.lg),

              const SectionHeader(title: 'Add items from catalog'),
              const SizedBox(height: AppSpacing.sm),
              TextField(
                onChanged: (v) => setState(() => _search = v.trim().toLowerCase()),
                decoration: const InputDecoration(
                  hintText: 'Search SKU or item name',
                  prefixIcon: Icon(Icons.search, color: AppColors.faint),
                ),
              ),
              const SizedBox(height: AppSpacing.sm),

              productsAsync.when(
                loading: () => const Center(child: Padding(padding: EdgeInsets.all(16), child: CircularProgressIndicator())),
                error: (e, _) => Text('Failed to load products: $e', style: const TextStyle(color: AppColors.danger)),
                data: (prods) {
                  final filtered = prods
                      .where((p) => _search.isEmpty || p.name.toLowerCase().contains(_search) || p.sku.contains(_search))
                      .take(25)
                      .toList();
                  if (filtered.isEmpty) {
                    return Text('No matching products found.', style: AppText.bodyMuted);
                  }
                  return Column(
                    children: filtered.map((Product p) {
                      return Container(
                        margin: const EdgeInsets.only(bottom: AppSpacing.sm),
                        padding: const EdgeInsets.symmetric(horizontal: AppSpacing.md, vertical: AppSpacing.sm),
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
                                  Text(p.name, style: AppText.body.copyWith(fontWeight: FontWeight.w600)),
                                  Text(
                                    '${currency.format(p.price)} / ${p.unit} · Stock: ${p.stock}',
                                    style: AppText.bodyMuted.copyWith(fontSize: 12.5),
                                  ),
                                ],
                              ),
                            ),
                            FilledButton.tonal(
                              onPressed: p.stock <= 0 ? null : () => ref.read(cartProvider.notifier).addProduct(p),
                              child: Text(p.stock <= 0 ? 'Out' : '+ Add'),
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
