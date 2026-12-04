import 'dart:math' as math;
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../theme/app_theme.dart';
import '../data/mock_data.dart';
import '../models/models.dart';
import '../widgets/stat_card.dart';

class LendingScreen extends StatelessWidget {
  const LendingScreen({super.key});

  @override
  Widget build(BuildContext context) {
    // Dukaan Score is presented on a 300–900 scale, CIBIL-style, so the
    // number is legible to anyone who has ever seen a credit score before.
    const minScore = 300;
    const maxScore = 900;
    final rawProgress = (MockData.dukaanScore - minScore) / (maxScore - minScore);
    final progress = math.min(1.0, math.max(0.0, rawProgress));

    return Scaffold(
      appBar: AppBar(title: const Text('Dukaan Score & loans')),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(AppSpacing.md, 0, AppSpacing.md, AppSpacing.xxl),
          children: [
            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(AppSpacing.lg),
              decoration: BoxDecoration(
                color: AppColors.surface,
                borderRadius: BorderRadius.circular(AppRadius.lg),
                border: Border.all(color: AppColors.border),
              ),
              child: Column(
                children: [
                  SizedBox(
                    width: 168,
                    height: 168,
                    child: Stack(
                      alignment: Alignment.center,
                      children: [
                        SizedBox(
                          width: 168,
                          height: 168,
                          child: CircularProgressIndicator(
                            value: 1.0,
                            strokeWidth: 12,
                            color: AppColors.border,
                          ),
                        ),
                        SizedBox(
                          width: 168,
                          height: 168,
                          child: CircularProgressIndicator(
                            value: progress,
                            strokeWidth: 12,
                            backgroundColor: Colors.transparent,
                            valueColor: const AlwaysStoppedAnimation(AppColors.primary),
                            strokeCap: StrokeCap.round,
                          ),
                        ),
                        Column(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Text('${MockData.dukaanScore}', style: AppText.figureLg),
                            Text('/ $maxScore', style: AppText.bodyMuted),
                          ],
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: AppSpacing.sm),
                  const StatusPill(text: 'Good — loan eligible', background: AppColors.successSoft, foreground: AppColors.success),
                  const SizedBox(height: 6),
                  Text(
                    'Built from 6 months of transaction, Udhaar and payment data',
                    style: AppText.bodyMuted,
                    textAlign: TextAlign.center,
                  ),
                ],
              ),
            ),
            const SizedBox(height: AppSpacing.lg),
            const SectionHeader(title: 'What feeds your score'),
            const SizedBox(height: AppSpacing.sm),
            ...MockData.scoreFactors.map((f) => _FactorRow(factor: f)),
            const SizedBox(height: AppSpacing.lg),
            const SectionHeader(title: 'Working capital offers'),
            const SizedBox(height: AppSpacing.sm),
            ...MockData.loanOffers.map((o) => _LoanOfferCard(offer: o)),
          ],
        ),
      ),
    );
  }
}

class _FactorRow extends StatelessWidget {
  final ScoreFactor factor;
  const _FactorRow({required this.factor});

  @override
  Widget build(BuildContext context) {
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
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(factor.label, style: AppText.body.copyWith(fontWeight: FontWeight.w700)),
              Text('${(factor.value * 100).round()}%', style: AppText.body),
            ],
          ),
          const SizedBox(height: 8),
          ClipRRect(
            borderRadius: BorderRadius.circular(6),
            child: LinearProgressIndicator(
              value: factor.value,
              minHeight: 8,
              backgroundColor: AppColors.background,
              valueColor: const AlwaysStoppedAnimation(AppColors.primary),
            ),
          ),
          const SizedBox(height: 6),
          Text(factor.detail, style: AppText.bodyMuted.copyWith(fontSize: 12.5)),
        ],
      ),
    );
  }
}

class _LoanOfferCard extends StatelessWidget {
  final LoanOffer offer;
  const _LoanOfferCard({required this.offer});

  @override
  Widget build(BuildContext context) {
    final currency = NumberFormat.currency(locale: 'en_IN', symbol: '₹', decimalDigits: 0);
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
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Row(
                children: [
                  Container(
                    width: 36,
                    height: 36,
                    decoration: BoxDecoration(
                      color: AppColors.primarySoft,
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: const Icon(Icons.account_balance_outlined, size: 18, color: AppColors.primary),
                  ),
                  const SizedBox(width: 10),
                  Text(offer.lender, style: AppText.h2),
                ],
              ),
              Text('${offer.interestRatePct}% p.a.', style: AppText.bodyMuted),
            ],
          ),
          const SizedBox(height: AppSpacing.sm),
          Text(currency.format(offer.amount), style: AppText.figure),
          Text('Tenure: ${offer.tenure}', style: AppText.bodyMuted),
          const SizedBox(height: AppSpacing.sm),
          SizedBox(
            width: double.infinity,
            child: ElevatedButton(
              onPressed: () {
                ScaffoldMessenger.of(context).showSnackBar(
                  SnackBar(content: Text('Application started with ${offer.lender}')),
                );
              },
              child: const Text('Check eligibility'),
            ),
          ),
        ],
      ),
    );
  }
}
