import 'dart:async';
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../theme/app_theme.dart';

class _CapturedLine {
  final String heard;
  final String parsed;
  final double amount;
  _CapturedLine({required this.heard, required this.parsed, required this.amount});
}

class VoiceCaptureScreen extends StatefulWidget {
  const VoiceCaptureScreen({super.key});

  @override
  State<VoiceCaptureScreen> createState() => _VoiceCaptureScreenState();
}

class _VoiceCaptureScreenState extends State<VoiceCaptureScreen>
    with SingleTickerProviderStateMixin {
  bool _listening = true;
  late final AnimationController _pulse;
  final List<_CapturedLine> _lines = [];

  final _sampleLines = <_CapturedLine>[
    _CapturedLine(heard: '"paanch Parle-G, ek Maggi"', parsed: '5 × Parle-G, 1 × Maggi', amount: 64),
    _CapturedLine(heard: '"do Surf Excel chhota"', parsed: '2 × Surf Excel (small)', amount: 40),
    _CapturedLine(heard: '"ek Amul doodh, ek Tata namak"', parsed: '1 × Amul Milk, 1 × Tata Salt', amount: 57),
    _CapturedLine(heard: '"teen Maggi, ek Colgate"', parsed: '3 × Maggi, 1 × Colgate', amount: 97),
  ];

  @override
  void initState() {
    super.initState();
    _pulse = AnimationController(vsync: this, duration: const Duration(milliseconds: 1400))..repeat(reverse: true);
  }

  @override
  void dispose() {
    _pulse.dispose();
    super.dispose();
  }

  void _simulateSale() {
    if (!_listening) return;
    final line = _sampleLines[_lines.length % _sampleLines.length];
    setState(() => _lines.insert(0, line));
  }

  @override
  Widget build(BuildContext context) {
    final currency = NumberFormat.currency(locale: 'en_IN', symbol: '₹', decimalDigits: 0);

    return Scaffold(
      backgroundColor: AppColors.primaryDark,
      appBar: AppBar(
        backgroundColor: AppColors.primaryDark,
        iconTheme: const IconThemeData(color: Colors.white),
        title: Text('Counter mic', style: AppText.h1.copyWith(color: Colors.white)),
      ),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.symmetric(vertical: AppSpacing.lg),
            child: Column(
              children: [
                AnimatedBuilder(
                  animation: _pulse,
                  builder: (context, child) {
                    final scale = _listening ? 1 + (_pulse.value * 0.08) : 1.0;
                    return Transform.scale(scale: scale, child: child);
                  },
                  child: GestureDetector(
                    onTap: () => setState(() => _listening = !_listening),
                    child: Container(
                      width: 110,
                      height: 110,
                      decoration: BoxDecoration(
                        color: _listening ? AppColors.accent : Colors.white24,
                        shape: BoxShape.circle,
                      ),
                      child: Icon(
                        _listening ? Icons.mic_rounded : Icons.mic_off_rounded,
                        size: 46,
                        color: _listening ? AppColors.primaryDark : Colors.white70,
                      ),
                    ),
                  ),
                ),
                const SizedBox(height: AppSpacing.md),
                Text(
                  _listening ? 'Listening at the counter' : 'Paused',
                  style: AppText.h2.copyWith(color: Colors.white),
                ),
                const SizedBox(height: 4),
                Text(
                  'Offline-first · syncs automatically',
                  style: AppText.bodyMuted.copyWith(color: Colors.white60),
                ),
                const SizedBox(height: AppSpacing.md),
                OutlinedButton.icon(
                  onPressed: _simulateSale,
                  style: OutlinedButton.styleFrom(
                    foregroundColor: Colors.white,
                    side: const BorderSide(color: Colors.white38),
                  ),
                  icon: const Icon(Icons.play_arrow_rounded, size: 18),
                  label: const Text('Simulate a sale (demo)'),
                ),
              ],
            ),
          ),
          Expanded(
            child: Container(
              width: double.infinity,
              decoration: const BoxDecoration(
                color: AppColors.background,
                borderRadius: BorderRadius.vertical(top: Radius.circular(28)),
              ),
              child: _lines.isEmpty
                  ? Center(
                      child: Padding(
                        padding: const EdgeInsets.all(AppSpacing.xl),
                        child: Text(
                          'Captured sales will appear here as structured entries — no scanning, no screen taps.',
                          textAlign: TextAlign.center,
                          style: AppText.bodyMuted,
                        ),
                      ),
                    )
                  : ListView.separated(
                      padding: const EdgeInsets.all(AppSpacing.md),
                      itemCount: _lines.length,
                      separatorBuilder: (_, __) => const SizedBox(height: AppSpacing.sm),
                      itemBuilder: (context, i) {
                        final line = _lines[i];
                        return Container(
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
                                  const Icon(Icons.graphic_eq_rounded, size: 14, color: AppColors.faint),
                                  const SizedBox(width: 6),
                                  Expanded(
                                    child: Text(line.heard, style: AppText.bodyMuted.copyWith(fontStyle: FontStyle.italic)),
                                  ),
                                ],
                              ),
                              const SizedBox(height: 6),
                              Row(
                                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                children: [
                                  Expanded(child: Text(line.parsed, style: AppText.body)),
                                  Text(currency.format(line.amount), style: AppText.body.copyWith(fontWeight: FontWeight.w700)),
                                ],
                              ),
                            ],
                          ),
                        );
                      },
                    ),
            ),
          ),
        ],
      ),
    );
  }
}
