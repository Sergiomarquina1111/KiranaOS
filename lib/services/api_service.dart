import 'dart:convert';

import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter_dotenv/flutter_dotenv.dart';
import 'package:http/http.dart' as http;

class ApiException implements Exception {
  final String message;
  ApiException(this.message);

  @override
  String toString() => message;
}

/// Talks to the Python backend. Every request carries the signed-in user's token.
class ApiService {
  String get _base => dotenv.env['API_BASE_URL'] ?? 'http://10.0.2.2:8000';

  Future<Map<String, String>> _headers() async {
    final token = await FirebaseAuth.instance.currentUser?.getIdToken();
    return {
      'Content-Type': 'application/json',
      if (token != null) 'Authorization': 'Bearer $token',
    };
  }

  Future<Map<String, dynamic>> post(String path, Map<String, dynamic> body) async {
    final res = await http.post(
      Uri.parse('$_base$path'),
      headers: await _headers(),
      body: jsonEncode(body),
    );
    return _decode(res);
  }

  Map<String, dynamic> _decode(http.Response res) {
    final data = jsonDecode(res.body);
    if (res.statusCode >= 300) {
      final detail = data is Map ? data['detail'] : null;
      throw ApiException(detail?.toString() ?? 'Request failed (${res.statusCode})');
    }
    return data as Map<String, dynamic>;
  }

  /// Records one scanned sale. The backend lowers stock and saves the sale.
  Future<Map<String, dynamic>> recordSale({
    required String barcode,
    int qty = 1,
    String payment = 'cash',
    String? customerId,
  }) {
    return post('/sales/scan', {
      'barcode': barcode,
      'qty': qty,
      'payment': payment,
      if (customerId != null) 'customer_id': customerId,
    });
  }
}
