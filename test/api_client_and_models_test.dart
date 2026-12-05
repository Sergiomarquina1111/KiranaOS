import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:kirana_os/models/models.dart';
import 'package:kirana_os/repositories/kirana_repository.dart';
import 'package:kirana_os/services/api_client.dart';

void main() {
  group('Model parsing', () {
    test('DashboardSummary, VoiceParseResponse, DukaanScoreResponse parse cleanly', () {
      final dash = DashboardSummary.fromJson({
        'shop_id': 'demo-shop',
        'sales_today_count': 4,
        'sales_today_total': 1250.5,
        'udhaar_outstanding': 8400,
        'overdue_customers_count': 2,
        'low_stock_count': 5,
        'product_count': 60,
      });
      expect(dash.shopId, 'demo-shop');
      expect(dash.salesTodayTotal, 1250.5);
      expect(dash.overdueCustomersCount, 2);

      final voice = VoiceParseResponse.fromJson({
        'items': [
          {'sku': 'parle-g-200g', 'name': 'Parle-G', 'qty': 2, 'unit_price': 10, 'confidence': 0.95}
        ],
        'payment_mode': 'udhaar',
        'customer_id': 'sharma-family',
        'tier_used': 'tier1',
        'confidence': 0.94,
        'fallback_used': false,
        'latency_ms': 42.5,
      });
      expect(voice.items.length, 1);
      expect(voice.items.first.lineTotal, 20.0);
      expect(voice.paymentMode, 'udhaar');

      final score = DukaanScoreResponse.fromJson({
        'shop_id': 'demo-shop',
        'score': 846,
        'min_score': 300,
        'max_score': 900,
        'band': 'Prime',
        'reconciled': true,
        'factors': [
          {
            'key': 'turnover_velocity',
            'name': 'Turnover',
            'reason_code': 'ACTIVE_SKU_VELOCITY',
            'weight': 0.25,
            'health_ratio': 0.9,
            'points': 210,
            'min_points': 75,
            'max_points': 225,
            'detail': '52/60 active SKUs',
          }
        ],
      });
      expect(score.score, 846);
      expect(score.reconciled, true);
      expect(score.factors.first.reasonCode, 'ACTIVE_SKU_VELOCITY');
    });
  });

  group('ApiClient & KiranaRepository', () {
    test('retries transient 503 on GET and injects Authorization / X-Dev-Uid headers', () async {
      int calls = 0;
      final mockHttp = MockClient((req) async {
        calls += 1;
        if (calls == 1) {
          return http.Response('unavailable', 503);
        }
        expect(req.headers['Authorization'], 'Bearer test-fb-token');
        return http.Response(
          jsonEncode({
            'shop_id': 'shop-1',
            'sales_today_count': 2,
            'sales_today_total': 300,
            'udhaar_outstanding': 0,
            'overdue_customers_count': 0,
            'low_stock_count': 1,
            'product_count': 10,
          }),
          200,
        );
      });

      final client = ApiClient(
        baseUrl: 'http://localhost:8000',
        httpClient: mockHttp,
        tokenProvider: () async => 'test-fb-token',
        demoMode: false,
      );
      final repo = KiranaRepository(client);
      final summary = await repo.fetchDashboardSummary();
      expect(calls, 2);
      expect(summary.salesTodayTotal, 300.0);
    });

    test('never retries POST and injects client-generated UUID idempotency_key on checkout', () async {
      int postCalls = 0;
      String? seenKey;
      final mockHttp = MockClient((req) async {
        postCalls += 1;
        final body = jsonDecode(req.body) as Map<String, dynamic>;
        seenKey = body['idempotency_key'] as String?;
        expect(req.headers['X-Dev-Uid'], 'demo-shop');
        return http.Response(
          jsonEncode({
            'id': 'sale-1',
            'total': 50.0,
            'payment': {'mode': 'cash'},
            'idempotency_key': seenKey,
            'ts': '2026-12-05T10:00:00Z',
          }),
          200,
        );
      });

      final client = ApiClient(
        baseUrl: 'http://localhost:8000',
        httpClient: mockHttp,
        demoMode: true,
        devUid: 'demo-shop',
      );
      final repo = KiranaRepository(client);
      final res = await repo.checkoutCart(
        items: const [CartLineItem(sku: 'parle-g-200g', name: 'Parle-G', unitPrice: 10, qty: 5)],
        paymentMode: 'cash',
      );
      expect(postCalls, 1);
      expect(seenKey, isNotNull);
      expect(res.total, 50.0);
    });
  });
}
