import 'package:material_ui/material_ui.dart';
import 'package:google_fonts/google_fonts.dart';

/// Design language for Kirana OS.
///
/// The palette is drawn from the counter itself, not a generic SaaS kit:
/// bottle-green (the colour of currency and of a well-stocked shelf),
/// turmeric/marigold (the accent colour of every Indian retail signage),
/// and a warm ledger-paper background instead of clinical white.
/// Numbers get a serif treatment — this is a ledger book turned digital,
/// so the big rupee figures should feel written down, not just displayed.
class AppColors {
  AppColors._();

  static const Color primary = Color(0xFF0E5C4A); // bottle green
  static const Color primaryDark = Color(0xFF073B30);
  static const Color primarySoft = Color(0xFFDCEAE3);

  static const Color accent = Color(0xFFE8A33D); // turmeric / marigold
  static const Color accentSoft = Color(0xFFFBEBD2);

  static const Color background = Color(0xFFFBF7F0); // ledger paper
  static const Color surface = Color(0xFFFFFFFF);
  static const Color border = Color(0xFFE6DFD1);

  static const Color ink = Color(0xFF1B1B18);
  static const Color muted = Color(0xFF6E6A61);
  static const Color faint = Color(0xFFA6A197);

  static const Color danger = Color(0xFFB23A2E); // rust red — alerts, overdue
  static const Color dangerSoft = Color(0xFFF3DEDA);
  static const Color success = Color(0xFF3F8F5F);
  static const Color successSoft = Color(0xFFDFEFE3);
}

class AppSpacing {
  AppSpacing._();
  static const double xs = 4;
  static const double sm = 8;
  static const double md = 16;
  static const double lg = 24;
  static const double xl = 32;
  static const double xxl = 48;
}

class AppRadius {
  AppRadius._();
  static const double sm = 8;
  static const double md = 14;
  static const double lg = 20;
}

class AppText {
  AppText._();

  // Fraunces carries the "ledger" personality on hero numbers and headers.
  static TextStyle display = GoogleFonts.fraunces(
    fontSize: 34,
    fontWeight: FontWeight.w600,
    height: 1.1,
    color: AppColors.ink,
    letterSpacing: -0.5,
  );

  static TextStyle figure = GoogleFonts.fraunces(
    fontSize: 28,
    fontWeight: FontWeight.w600,
    height: 1.05,
    color: AppColors.ink,
  );

  static TextStyle figureLg = GoogleFonts.fraunces(
    fontSize: 44,
    fontWeight: FontWeight.w600,
    height: 1.0,
    color: AppColors.ink,
    letterSpacing: -1,
  );

  // Manrope carries every working UI element — clean at small sizes.
  static TextStyle h1 = GoogleFonts.manrope(
    fontSize: 22,
    fontWeight: FontWeight.w700,
    color: AppColors.ink,
  );

  static TextStyle h2 = GoogleFonts.manrope(
    fontSize: 17,
    fontWeight: FontWeight.w700,
    color: AppColors.ink,
  );

  static TextStyle body = GoogleFonts.manrope(
    fontSize: 15,
    fontWeight: FontWeight.w500,
    color: AppColors.ink,
    height: 1.4,
  );

  static TextStyle bodyMuted = GoogleFonts.manrope(
    fontSize: 14,
    fontWeight: FontWeight.w500,
    color: AppColors.muted,
    height: 1.4,
  );

  static TextStyle label = GoogleFonts.manrope(
    fontSize: 12.5,
    fontWeight: FontWeight.w600,
    color: AppColors.muted,
  );

  static TextStyle button = GoogleFonts.manrope(
    fontSize: 15,
    fontWeight: FontWeight.w700,
    color: Colors.white,
  );
}

class AppTheme {
  AppTheme._();

  static ThemeData light() {
    final base = ThemeData(
      useMaterial3: true,
      colorScheme: ColorScheme.fromSeed(
        seedColor: AppColors.primary,
        primary: AppColors.primary,
        secondary: AppColors.accent,
        surface: AppColors.surface,
        error: AppColors.danger,
      ),
      scaffoldBackgroundColor: AppColors.background,
      fontFamily: GoogleFonts.manrope().fontFamily,
    );

    return base.copyWith(
      appBarTheme: AppBarTheme(
        backgroundColor: AppColors.background,
        surfaceTintColor: Colors.transparent,
        elevation: 0,
        centerTitle: false,
        iconTheme: const IconThemeData(color: AppColors.ink),
        titleTextStyle: AppText.h1,
      ),
      cardTheme: CardThemeData(
        color: AppColors.surface,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppRadius.md),
          side: const BorderSide(color: AppColors.border),
        ),
        margin: EdgeInsets.zero,
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          backgroundColor: AppColors.primary,
          foregroundColor: Colors.white,
          padding: const EdgeInsets.symmetric(vertical: 16, horizontal: 20),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(AppRadius.sm),
          ),
          elevation: 0,
          textStyle: AppText.button,
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: AppColors.ink,
          side: const BorderSide(color: AppColors.border, width: 1.2),
          padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 20),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(AppRadius.sm),
          ),
          textStyle: AppText.button.copyWith(color: AppColors.ink),
        ),
      ),
      dividerTheme: const DividerThemeData(
        color: AppColors.border,
        thickness: 1,
        space: 1,
      ),
      bottomNavigationBarTheme: BottomNavigationBarThemeData(
        backgroundColor: AppColors.surface,
        selectedItemColor: AppColors.primary,
        unselectedItemColor: AppColors.faint,
        selectedLabelStyle: AppText.label.copyWith(color: AppColors.primary),
        unselectedLabelStyle: AppText.label,
        type: BottomNavigationBarType.fixed,
        elevation: 0,
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: AppColors.surface,
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(AppRadius.sm),
          borderSide: const BorderSide(color: AppColors.border),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(AppRadius.sm),
          borderSide: const BorderSide(color: AppColors.border),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(AppRadius.sm),
          borderSide: const BorderSide(color: AppColors.primary, width: 1.5),
        ),
        hintStyle: AppText.bodyMuted,
      ),
    );
  }
}
