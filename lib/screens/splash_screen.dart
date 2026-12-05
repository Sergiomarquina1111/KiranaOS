import 'package:material_ui/material_ui.dart';
import '../theme/app_theme.dart';
import '../main.dart';

class SplashScreen extends StatelessWidget {
  const SplashScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.primary,
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: AppSpacing.xl),
          child: Column(
            children: [
              const Spacer(flex: 3),
              Container(
                width: 84,
                height: 84,
                decoration: BoxDecoration(
                  color: Colors.white.withValues(alpha: 0.12),
                  borderRadius: BorderRadius.circular(22),
                ),
                child: const Icon(Icons.storefront_rounded, color: AppColors.accent, size: 44),
              ),
              const SizedBox(height: AppSpacing.lg),
              Text(
                'Kirana OS',
                style: AppText.display.copyWith(color: Colors.white, fontSize: 38),
              ),
              const SizedBox(height: AppSpacing.sm),
              Text(
                'Make the invisible losses visible —\nfor free, until the data makes you a lender.',
                textAlign: TextAlign.center,
                style: AppText.body.copyWith(color: Colors.white.withValues(alpha: 0.82)),
              ),
              const Spacer(flex: 4),
              SizedBox(
                width: double.infinity,
                child: ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: AppColors.accent,
                    foregroundColor: AppColors.ink,
                  ),
                  onPressed: () {
                    Navigator.of(context).pushReplacement(
                      MaterialPageRoute(builder: (_) => const AppShell()),
                    );
                  },
                  child: const Text('Open my store'),
                ),
              ),
              const SizedBox(height: AppSpacing.xxl),
            ],
          ),
        ),
      ),
    );
  }
}
