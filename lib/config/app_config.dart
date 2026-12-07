import 'package:flutter_dotenv/flutter_dotenv.dart';

/// Runtime configuration passed via `--dart-define`.
///
/// Android emulator host alias: `--dart-define=API_BASE_URL=http://10.0.2.2:8000`
/// Physical phone on LAN:       `--dart-define=API_BASE_URL=http://<YOUR_LAN_IP>:8000`
/// Local demo auth bypass:      `--dart-define=DEMO=true` (maps to backend `AUTH_MODE=dev`)
class AppConfig {
  AppConfig._();

  static const String _envApiBaseUrl = String.fromEnvironment('API_BASE_URL', defaultValue: '');
  static const bool demoMode = bool.fromEnvironment('DEMO', defaultValue: false);
  static const String devUid = String.fromEnvironment('DEV_UID', defaultValue: 'demo-shop');
  static String? runtimeBaseUrlOverride;

  static String get defaultApiBaseUrl {
    if (_envApiBaseUrl.isNotEmpty) {
      return _normalizeBaseUrl(_envApiBaseUrl);
    }
    try {
      final dot = dotenv.maybeGet('API_BASE_URL');
      if (dot != null && dot.trim().isNotEmpty) {
        return _normalizeBaseUrl(dot.trim());
      }
    } catch (_) {
      // dotenv may not be initialized in unit/widget tests or when assets/.env is absent
    }
    return 'http://10.0.2.2:8000';
  }

  static String get apiBaseUrl {
    final override = runtimeBaseUrlOverride?.trim();
    if (override != null && override.isNotEmpty) {
      return _normalizeBaseUrl(override);
    }
    return defaultApiBaseUrl;
  }

  static void setRuntimeBaseUrl(String? raw) {
    final trimmed = raw?.trim();
    runtimeBaseUrlOverride = (trimmed == null || trimmed.isEmpty) ? null : _normalizeBaseUrl(trimmed);
  }

  static String _normalizeBaseUrl(String raw) {
    return raw.endsWith('/') ? raw.substring(0, raw.length - 1) : raw;
  }
}
