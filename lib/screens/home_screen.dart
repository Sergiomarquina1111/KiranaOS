import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../theme/app_theme.dart';
import '../data/mock_data.dart';
import '../widgets/stat_card.dart';
import 'voice_capture_screen.dart';

class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final currency = NumberFormat.currency(locale: 'en_IN', symbol: '₹', decimalDigits: 0);
    final deadStockCount = MockData.inventory.where((i) => i.status.name == 'dead').length;

    return Scaffold(
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(AppSpacing.md, AppSpacing.md, AppSpacing.md, AppSpacing.xxl),
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('Namaste, Prashant', style: AppText.bodyMuted),
                    const SizedBox(height: 2),
                    Text('Sharma General Store', style: AppText.h1),
                  ],
                ),
                Container(
                  width: 44,
                  height: 44,
                  decoration: BoxDecoration(
                    color: AppColors.primarySoft,
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: const Icon(Icons.person_outline, color: AppColors.primary),
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.lg),

            // Voice capture status — the core loop of the product.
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
                      child: const Icon(Icons.graphic_eq_rounded, color: AppColors.primaryDark, size: 28),
                    ),
                    const SizedBox(width: AppSpacing.md),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text('Listening at the counter', style: AppText.h2.copyWith(color: Colors.white)),
                          const SizedBox(height: 2),
                          Text(
                            'Speak sales as you pack — no tapping needed',
                            style: AppText.bodyMuted.copyWith(color: Colors.white.withOpacity(0.75)),
                          ),
                        ],
                      ),
                    ),
                    const Icon(Icons.chevron_right, color: Colors.white70),
                  ],
                ),
              ),
            ),
            const SizedBox(height: AppSpacing.lg),

            // Quick stats grid
            GridView.count(
              crossAxisCount: 2,
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              mainAxisSpacing: AppSpacing.sm,
              crossAxisSpacing: AppSpacing.sm,
              childAspectRatio: 1.5,
              children: [
                StatCard(
                  label: "TODAY'S SALES",
                  value: currency.format(MockData.todaysSales),
                  note: '+12% vs yesterday',
                  icon: Icons.trending_up,
                  accentColor: AppColors.success,
                ),
                StatCard(
                  label: 'UDHAAR OUTSTANDING',
                  value: currency.format(MockData.totalUdhaarOutstanding),
                  note: '${MockData.udhaarCustomers.where((c) => c.isOverdue).length} accounts overdue',
                  icon: Icons.menu_book_outlined,
                  accentColor: AppColors.danger,
                ),
                StatCard(
                  label: 'DEAD STOCK ALERT',
                  value: '$deadStockCount items',
                  note: '${currency.format(MockData.deadStockCapital)} capital locked',
                  icon: Icons.warning_amber_rounded,
                  accentColor: AppColors.danger,
                ),
                StatCard(
                  label: 'DUKAAN SCORE',
                  value: '${MockData.dukaanScore}',
                  note: 'Good — eligible for loans',
                  icon: Icons.speed_rounded,
                  accentColor: AppColors.primary,
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.lg),

            const SectionHeader(title: 'Recent transactions'),
            const SizedBox(height: AppSpacing.sm),
            Container(
              decoration: BoxDecoration(
                color: AppColors.surface,
                borderRadius: BorderRadius.circular(AppRadius.md),
                border: Border.all(color: AppColors.border),
              ),
              child: Column(
                children: List.generate(MockData.recentTransactions.length, (i) {
                  final t = MockData.recentTransactions[i];
                  final isLast = i == MockData.recentTransactions.length - 1;
                  return Container(
                    padding: const EdgeInsets.symmetric(horizontal: AppSpacing.md, vertical: 12),
                    decoration: BoxDecoration(
                      border: isLast ? null : const Border(bottom: BorderSide(color: AppColors.border)),
                    ),
                    child: Row(
                      children: [
                        const Icon(Icons.mic_none_rounded, size: 18, color: AppColors.faint),
                        const SizedBox(width: 10),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text('${t.quantity} × ${t.itemName}', style: AppText.body),
                              Text(DateFormat.jm().format(t.time), style: AppText.bodyMuted.copyWith(fontSize: 12)),
                            ],
                          ),
                        ),
                        Text(currency.format(t.amount), style: AppText.body.copyWith(fontWeight: FontWeight.w700)),
                      ],
                    ),
                  );
                }),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
