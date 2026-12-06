import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/models.dart';
import '../state/providers.dart';
import '../theme/app_theme.dart';
import '../widgets/stat_card.dart';

class CopilotChatScreen extends ConsumerStatefulWidget {
  const CopilotChatScreen({super.key});

  @override
  ConsumerState<CopilotChatScreen> createState() => _CopilotChatScreenState();
}

class _CopilotChatScreenState extends ConsumerState<CopilotChatScreen> {
  final TextEditingController _ctrl = TextEditingController();

  static const _quickPrompts = [
    'kaunsa maal kal tak khatam hoga?',
    'kisse paisa nikalna hai?',
    'is hafte kya mangwana chahiye?',
    'mera Dukaan Score kaise badhaun?',
  ];

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  void _submit() {
    final text = _ctrl.text.trim();
    if (text.isEmpty) return;
    _ctrl.clear();
    ref.read(copilotProvider.notifier).ask(text);
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(copilotProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Dukaan Copilot')),
      body: SafeArea(
        child: Column(
          children: [
            SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              padding: const EdgeInsets.symmetric(horizontal: AppSpacing.md, vertical: AppSpacing.xs),
              child: Row(
                children: _quickPrompts
                    .map(
                      (q) => Padding(
                        padding: const EdgeInsets.only(right: AppSpacing.sm),
                        child: ActionChip(
                          label: Text(q, style: const TextStyle(fontSize: 12)),
                          onPressed: state.loading ? null : () => ref.read(copilotProvider.notifier).ask(q),
                        ),
                      ),
                    )
                    .toList(),
              ),
            ),
            if (state.error != null)
              Container(
                margin: const EdgeInsets.symmetric(horizontal: AppSpacing.md, vertical: AppSpacing.xs),
                padding: const EdgeInsets.all(AppSpacing.sm),
                decoration: BoxDecoration(color: AppColors.dangerSoft, borderRadius: BorderRadius.circular(AppRadius.sm)),
                child: Text(state.error!, style: AppText.body.copyWith(color: AppColors.danger, fontSize: 13)),
              ),
            Expanded(
              child: state.messages.isEmpty
                  ? Center(
                      child: Padding(
                        padding: const EdgeInsets.all(AppSpacing.lg),
                        child: Text(
                          'Ask in Hinglish or English about stockouts, Udhaar recovery, ONDC quotes, or Dukaan Score.',
                          style: AppText.bodyMuted,
                          textAlign: TextAlign.center,
                        ),
                      ),
                    )
                  : ListView.builder(
                      padding: const EdgeInsets.all(AppSpacing.md),
                      itemCount: state.messages.length,
                      itemBuilder: (context, idx) {
                        final msg = state.messages[idx];
                        if (msg.role == 'user') {
                          return Align(
                            alignment: Alignment.centerRight,
                            child: Container(
                              margin: const EdgeInsets.only(bottom: AppSpacing.sm),
                              padding: const EdgeInsets.all(AppSpacing.md),
                              decoration: BoxDecoration(
                                color: AppColors.primary,
                                borderRadius: BorderRadius.circular(AppRadius.md),
                              ),
                              child: Text(msg.text, style: AppText.body.copyWith(color: Colors.white)),
                            ),
                          );
                        }
                        return _AssistantRunBubble(
                          message: msg,
                          onConfirmCard: (card) {
                            ref.read(copilotProvider.notifier).confirmActionCard(msg.run!.runId, card);
                          },
                        );
                      },
                    ),
            ),
            if (state.loading) const LinearProgressIndicator(),
            Padding(
              padding: const EdgeInsets.all(AppSpacing.md),
              child: Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: _ctrl,
                      textInputAction: TextInputAction.send,
                      onSubmitted: (_) => _submit(),
                      decoration: const InputDecoration(hintText: 'Ask Dukaan Copilot...'),
                    ),
                  ),
                  const SizedBox(width: AppSpacing.sm),
                  ElevatedButton(
                    style: ElevatedButton.styleFrom(minimumSize: const Size(56, 52)),
                    onPressed: state.loading ? null : _submit,
                    child: const Icon(Icons.send_rounded),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _AssistantRunBubble extends StatelessWidget {
  final CopilotMessage message;
  final ValueChanged<ActionCard> onConfirmCard;

  const _AssistantRunBubble({required this.message, required this.onConfirmCard});

  @override
  Widget build(BuildContext context) {
    final run = message.run;
    return Padding(
      padding: const EdgeInsets.only(bottom: AppSpacing.md),
      child: Material(
        color: AppColors.surface,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppRadius.md),
          side: const BorderSide(color: AppColors.border),
        ),
        clipBehavior: Clip.antiAlias,
        child: Padding(
          padding: const EdgeInsets.all(AppSpacing.md),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
          if (run != null) ...[
            Row(
              children: [
                StatusPill(
                  text: run.groundedness.passed
                      ? 'Grounded ${(run.groundedness.score * 100).toStringAsFixed(0)}%'
                      : 'Check claims',
                  background: run.groundedness.passed ? AppColors.successSoft : AppColors.dangerSoft,
                  foreground: run.groundedness.passed ? AppColors.success : AppColors.danger,
                ),
                const SizedBox(width: AppSpacing.sm),
                Text('${run.latencyMs.toStringAsFixed(0)} ms', style: AppText.label),
              ],
            ),
            const SizedBox(height: AppSpacing.sm),
          ],
          Text(message.text, style: AppText.body),
          if (run != null && run.actionCards.isNotEmpty) ...[
            const SizedBox(height: AppSpacing.md),
            ...run.actionCards.map((card) {
              final confirmed = card.status == 'confirmed';
              return Container(
                margin: const EdgeInsets.only(bottom: AppSpacing.sm),
                padding: const EdgeInsets.all(AppSpacing.md),
                decoration: BoxDecoration(
                  color: AppColors.background,
                  borderRadius: BorderRadius.circular(AppRadius.sm),
                  border: Border.all(color: confirmed ? AppColors.success : AppColors.accent),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(card.title, style: AppText.h2),
                    const SizedBox(height: 4),
                    Text(card.summary, style: AppText.bodyMuted),
                    const SizedBox(height: AppSpacing.sm),
                    SizedBox(
                      width: double.infinity,
                      child: ElevatedButton.icon(
                        style: ElevatedButton.styleFrom(
                          minimumSize: const Size.fromHeight(48),
                          backgroundColor: confirmed ? AppColors.success : AppColors.primary,
                        ),
                        onPressed: confirmed ? null : () => onConfirmCard(card),
                        icon: Icon(confirmed ? Icons.check_circle : Icons.verified_user_outlined),
                        label: Text(confirmed ? 'Confirmed' : 'Confirm & Execute'),
                      ),
                    ),
                  ],
                ),
              );
            }),
          ],
          if (run != null && run.toolTrace.isNotEmpty)
            ExpansionTile(
              tilePadding: EdgeInsets.zero,
              title: Text('Show reasoning trace (${run.toolTrace.length} tools)', style: AppText.label),
              children: run.toolTrace
                  .map(
                    (step) => Container(
                      width: double.infinity,
                      margin: const EdgeInsets.only(bottom: AppSpacing.xs),
                      padding: const EdgeInsets.all(AppSpacing.sm),
                      decoration: BoxDecoration(
                        color: AppColors.background,
                        borderRadius: BorderRadius.circular(AppRadius.sm),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            '${step.tool} (${step.kind}) · ${step.latencyMs.toStringAsFixed(1)} ms',
                            style: AppText.body.copyWith(fontWeight: FontWeight.w700, fontSize: 13),
                          ),
                          Text('args: ${step.args}', style: AppText.bodyMuted.copyWith(fontSize: 12)),
                          Text('result: ${step.result}', style: AppText.bodyMuted.copyWith(fontSize: 12), maxLines: 4, overflow: TextOverflow.ellipsis),
                        ],
                      ),
                    ),
                  )
                  .toList(),
            ),
        ],
          ),
        ),
      ),
    );
  }
}
