import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../models/models.dart';
import '../state/providers.dart';
import '../theme/app_theme.dart';
import '../widgets/stat_card.dart';

class LendingScreen extends ConsumerStatefulWidget {
  const LendingScreen({super.key});

  @override
  ConsumerState<LendingScreen> createState() => _LendingScreenState();
}

class _LendingScreenState extends ConsumerState<LendingScreen> {
  int _targetGain = 40;
  bool _simulating = false;
  ScoreSimulationResponse? _simResult;
  Map<String, dynamic>? _lenderSummary;

  Future<void> _runSimulation(int gain) async {
    setState(() {
      _targetGain = gain;
      _simulating = true;
    });
    try {
      final res = await ref.read(kiranaRepositoryProvider).simulateScore(targetGain: gain);
      if (mounted) {
        setState(() {
          _simResult = res;
          _simulating = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() => _simulating = false);
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Simulation failed: $e')));
      }
    }
  }

  Future<void> _openLenderSummary() async {
    try {
      final data = _lenderSummary ?? await ref.read(kiranaRepositoryProvider).fetchLenderSummary();
      if (!mounted) return;
      setState(() => _lenderSummary = data);
      await showModalBottomSheet(
        context: context,
        backgroundColor: AppColors.background,
        isScrollControlled: true,
        shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(20))),
        builder: (ctx) => DraggableScrollableSheet(
          expand: false,
          initialChildSize: 0.65,
          builder: (_, scrollCtrl) => ListView(
            controller: scrollCtrl,
            padding: const EdgeInsets.all(AppSpacing.lg),
            children: [
              Text('Lender Underwriting Summary', style: AppText.h1),
              const SizedBox(height: AppSpacing.xs),
              Text(data['export_note']?.toString() ?? '', style: AppText.bodyMuted),
              const Divider(height: 24),
              Text('Shop: ${(data['shop'] as Map?)?['name'] ?? ''}', style: AppText.h2),
              Text(
                'Score: ${(data['dukaan_score'] as Map?)?['score']}/900 (${(data['dukaan_score'] as Map?)?['band']})',
                style: AppText.body,
              ),
              const SizedBox(height: AppSpacing.md),
              Text('Financial Telemetry:', style: AppText.label),
              const SizedBox(height: 4),
              ...((data['financial_telemetry'] as Map? ?? const {}).entries).map(
                (e) => Padding(
                  padding: const EdgeInsets.symmetric(vertical: 2),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text(e.key, style: AppText.bodyMuted),
                      Text('${e.value}', style: AppText.body.copyWith(fontWeight: FontWeight.w600)),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      );
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Summary failed: $e')));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final scoreAsync = ref.watch(scoreProvider);
    final currency = NumberFormat.currency(locale: 'en_IN', symbol: '₹', decimalDigits: 0);

    return Scaffold(
      appBar: AppBar(title: const Text('Dukaan Score & Loans')),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: () async => ref.invalidate(scoreProvider),
          child: scoreAsync.when(
            loading: () => const Center(child: CircularProgressIndicator()),
            error: (e, _) => ListView(
              padding: const EdgeInsets.all(AppSpacing.lg),
              children: [
                Text('Failed to load Dukaan Score: $e', style: const TextStyle(color: AppColors.danger)),
                ElevatedButton(onPressed: () => ref.invalidate(scoreProvider), child: const Text('Retry')),
              ],
            ),
            data: (sc) {
              final progress = math.min(1.0, math.max(0.0, (sc.score - 300) / 600.0));
              return ListView(
                padding: const EdgeInsets.fromLTRB(AppSpacing.md, 0, AppSpacing.md, AppSpacing.xxl),
                children: [
                  Container(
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
                              const SizedBox(
                                width: 168,
                                height: 168,
                                child: CircularProgressIndicator(value: 1.0, strokeWidth: 12, color: AppColors.border),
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
                                  Text('${sc.score}', style: AppText.figureLg),
                                  Text('/ ${sc.maxScore}', style: AppText.bodyMuted),
                                ],
                              ),
                            ],
                          ),
                        ),
                        const SizedBox(height: AppSpacing.sm),
                        StatusPill(
                          text: '${sc.band} · Reconciled',
                          background: sc.score >= 680 ? AppColors.successSoft : AppColors.accentSoft,
                          foreground: sc.score >= 680 ? AppColors.success : const Color(0xFF8A5A16),
                        ),
                        const SizedBox(height: AppSpacing.md),
                        OutlinedButton.icon(
                          onPressed: _openLenderSummary,
                          icon: const Icon(Icons.description_outlined, size: 18),
                          label: const Text('View Lender Summary'),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: AppSpacing.lg),

                  const SectionHeader(title: 'How do I improve my score?'),
                  const SizedBox(height: AppSpacing.sm),
                  Wrap(
                    spacing: AppSpacing.sm,
                    children: [20, 40, 60]
                        .map(
                          (g) => ChoiceChip(
                            label: Text('Improve +$g pts'),
                            selected: _targetGain == g,
                            onSelected: _simulating ? null : (_) => _runSimulation(g),
                          ),
                        )
                        .toList(),
                  ),
                  if (_simulating)
                    const Padding(padding: EdgeInsets.symmetric(vertical: 12), child: LinearProgressIndicator()),
                  if (_simResult != null) ...[
                    const SizedBox(height: AppSpacing.sm),
                    Container(
                      padding: const EdgeInsets.all(AppSpacing.md),
                      decoration: BoxDecoration(
                        color: AppColors.primarySoft,
                        borderRadius: BorderRadius.circular(AppRadius.md),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            _simResult!.feasible
                                ? 'Path to ${_simResult!.projectedScore} (+${_simResult!.achievedGain} pts) · Cost ${currency.format(_simResult!.totalCostRs)}'
                                : (_simResult!.reason ?? 'Infeasible gain target'),
                            style: AppText.h2,
                          ),
                          const SizedBox(height: AppSpacing.xs),
                          ..._simResult!.selectedActions.map(
                            (a) => Padding(
                              padding: const EdgeInsets.symmetric(vertical: 3),
                              child: Text('• ${a.label} (+${a.stepGain} pts)', style: AppText.body),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],

                  const SizedBox(height: AppSpacing.lg),
                  const SectionHeader(title: 'Per-Factor Breakdown'),
                  const SizedBox(height: AppSpacing.sm),
                  ...sc.factors.map((f) => Container(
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
                                Expanded(child: Text(f.name, style: AppText.body.copyWith(fontWeight: FontWeight.w700))),
                                Text('${f.points} / ${f.maxPoints} pts', style: AppText.h2.copyWith(fontSize: 15)),
                              ],
                            ),
                            const SizedBox(height: 4),
                            StatusPill(
                              text: f.reasonCode,
                              background: AppColors.background,
                              foreground: AppColors.muted,
                            ),
                            const SizedBox(height: 8),
                            ClipRRect(
                              borderRadius: BorderRadius.circular(6),
                              child: LinearProgressIndicator(
                                value: f.healthRatio.clamp(0.0, 1.0),
                                minHeight: 8,
                                backgroundColor: AppColors.border,
                                valueColor: const AlwaysStoppedAnimation(AppColors.primary),
                              ),
                            ),
                            const SizedBox(height: 6),
                            Text(f.detail, style: AppText.bodyMuted.copyWith(fontSize: 12.5)),
                          ],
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
}
