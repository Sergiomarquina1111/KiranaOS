import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../state/providers.dart';
import '../theme/app_theme.dart';

/// Phase 5a live placeholder (Phase 5b builds full quote spread & PO list).
class SourcingScreen extends ConsumerWidget {
  const SourcingScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final velAsync = ref.watch(inventoryVelocityProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Sourcing · ONDC')),
      body: SafeArea(
        child: velAsync.when(
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (e, _) => Center(child: Text('Error loading sourcing data: $e')),
          data: (vel) => ListView(
            padding: const EdgeInsets.all(AppSpacing.md),
            children: vel.reorderRecommendations
                .map(
                  (it) => Container(
                    margin: const EdgeInsets.only(bottom: AppSpacing.sm),
                    padding: const EdgeInsets.all(AppSpacing.md),
                    decoration: BoxDecoration(
                      color: AppColors.surface,
                      borderRadius: BorderRadius.circular(AppRadius.md),
                      border: Border.all(color: AppColors.border),
                    ),
                    child: Text(
                      '${it.name}: reorder ${it.suggestedReorderQty ?? 0} via ${it.bestSupplier ?? "ONDC Direct"}',
                      style: AppText.body,
                    ),
                  ),
                )
                .toList(),
          ),
        ),
      ),
    );
  }
}
