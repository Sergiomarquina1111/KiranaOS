import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:firebase_auth/firebase_auth.dart';
import 'package:http/http.dart' as http;

import '../config/app_config.dart';

class ApiException implements Exception {
  final int statusCode;
  final String message;

  const ApiException(this.statusCode, this.message);

  @override
  String toString() => 'ApiException($statusCode): $message';
}

typedef TokenProvider = Future<String?> Function();

/// Typed HTTP client with Firebase ID token (or dev uid in DEMO=true),
/// request timeouts, and automatic retry ONLY for idempotent GET requests.
class ApiClient {
  final String baseUrl;
  final http.Client _http;
  final TokenProvider? _tokenProvider;
  final bool demoMode;
  final String devUid;
  final Duration timeout;
  final int maxGetRetries;

  ApiClient({
    String? baseUrl,
    http.Client? httpClient,
    TokenProvider? tokenProvider,
    bool? demoMode,
    String? devUid,
    this.timeout = const Duration(seconds: 20),
    this.maxGetRetries = 2,
  })  : baseUrl = baseUrl ?? AppConfig.apiBaseUrl,
        _http = httpClient ?? http.Client(),
        _tokenProvider = tokenProvider,
        demoMode = demoMode ?? AppConfig.demoMode,
        devUid = devUid ?? AppConfig.devUid;

  Future<Map<String, String>> _headers() async {
    final headers = <String, String>{
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    };
    if (demoMode) {
      headers['X-Dev-Uid'] = devUid;
      return headers;
    }
    String? token;
    if (_tokenProvider != null) {
      token = await _tokenProvider.call();
    } else {
      token = await FirebaseAuth.instance.currentUser?.getIdToken();
    }
    if (token != null && token.isNotEmpty) {
      headers['Authorization'] = 'Bearer $token';
    }
    return headers;
  }

  Uri _uri(String path, [Map<String, String>? query]) {
    final cleanPath = path.startsWith('/') ? path : '/$path';
    final uri = Uri.parse('$baseUrl$cleanPath');
    return query == null || query.isEmpty ? uri : uri.replace(queryParameters: query);
  }

  /// Retries transient transport/5xx errors for idempotent GET requests only.
  Future<dynamic> get(String path, {Map<String, String>? query}) async {
    int attempt = 0;
    while (true) {
      attempt += 1;
      try {
        final res = await _http.get(_uri(path, query), headers: await _headers()).timeout(timeout);
        if (res.statusCode >= 500 && attempt <= maxGetRetries) {
          await Future<void>.delayed(Duration(milliseconds: 250 * attempt));
          continue;
        }
        return _decode(res);
      } on TimeoutException {
        if (attempt <= maxGetRetries) {
          await Future<void>.delayed(Duration(milliseconds: 250 * attempt));
          continue;
        }
        throw const ApiException(408, 'Request timed out. Check backend connection.');
      } on SocketException {
        if (attempt <= maxGetRetries) {
          await Future<void>.delayed(Duration(milliseconds: 250 * attempt));
          continue;
        }
        throw const ApiException(503, 'Cannot reach server. Make sure backend is running.');
      }
    }
  }

  /// Sends POST once (never retried automatically unless caller explicitly passes idempotency).
  Future<dynamic> post(
    String path,
    Map<String, dynamic> body, {
    Duration? requestTimeout,
  }) async {
    try {
      final res = await _http
          .post(_uri(path), headers: await _headers(), body: jsonEncode(body))
          .timeout(requestTimeout ?? timeout);
      return _decode(res);
    } on TimeoutException {
      throw const ApiException(408, 'Request timed out while waiting for server.');
    } on SocketException {
      throw const ApiException(503, 'Cannot reach server. Make sure backend is running.');
    }
  }

  dynamic _decode(http.Response res) {
    dynamic decoded;
    if (res.body.isNotEmpty) {
      try {
        decoded = jsonDecode(res.body);
      } catch (_) {
        decoded = res.body;
      }
    }
    if (res.statusCode >= 300) {
      String msg = 'Request failed (${res.statusCode})';
      if (decoded is Map && decoded['detail'] != null) {
        msg = decoded['detail'].toString();
      } else if (decoded is String && decoded.isNotEmpty) {
        msg = decoded;
      }
      throw ApiException(res.statusCode, msg);
    }
    return decoded;
  }
}
