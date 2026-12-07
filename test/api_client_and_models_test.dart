import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:kirana_os/config/app_config.dart';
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

    test('parses P1 velocity quotes/reorder spread and calls upsertProduct, fetchAgentRuns, fetchPurchaseOrders', () async {
      final requestsSeen = <String>[];
      final mockHttp = MockClient((req) async {
        requestsSeen.add('${req.method} ${req.url.path}');
        if (req.url.path == '/products' && req.method == 'POST') {
          final body = jsonDecode(req.body) as Map<String, dynamic>;
          return http.Response(jsonEncode({...body, 'id': body['sku']}), 201);
        }
        if (req.url.path == '/agent/runs') {
          return http.Response(
            jsonEncode({
              'shop_id': 'demo-shop',
              'runs': [
                {
                  'run_id': 'run-1',
                  'question': 'draft po',
                  'intent': 'draft_po',
                  'answer': 'Draft prepared',
                  'groundedness': {'score': 1.0, 'passed': true},
                  'action_cards': [
                    {
                      'action_id': 'act-po-1',
                      'action_type': 'create_purchase_order',
                      'title': 'Draft PO (1 SKU)',
                      'summary': 'Rs 450 via ONDC Direct',
                      'payload': {},
                      'confirmation_token': 'tok-po-1',
                      'expires_at': 9999999999,
                      'status': 'draft',
                    }
                  ],
                  'tool_trace': [],
                  'latency_ms': 14.0,
                }
              ],
            }),
            200,
          );
        }
        if (req.url.path == '/agent/purchase-orders') {
          return http.Response(
            jsonEncode({
              'shop_id': 'demo-shop',
              'purchase_orders': [
                {'id': 'po-1', 'supplier': 'ONDC Direct', 'total_cost': 450, 'status': 'confirmed', 'ts': '2026-12-05T10:00:00Z', 'lines': []}
              ],
            }),
            200,
          );
        }
        if (req.url.path == '/agent/chat') {
          return http.Response(
            jsonEncode({
              'run_id': 'run-2',
              'question': 'draft',
              'intent': 'draft_po',
              'answer': 'Created PO draft',
              'groundedness': {'score': 1.0, 'passed': true},
              'action_cards': [],
              'tool_trace': [],
              'latency_ms': 10.0,
            }),
            200,
          );
        }
        return http.Response('{}', 200);
      });

      final client = ApiClient(
        baseUrl: 'http://localhost:8001',
        httpClient: mockHttp,
        demoMode: true,
        devUid: 'demo-shop',
      );
      final repo = KiranaRepository(client);

      final prod = await repo.upsertProduct(
        sku: 'new-chai-250g',
        barcode: 'new-chai-250g',
        name: 'New Chai 250g',
        price: 150,
        cost: 120,
        stock: 15,
      );
      expect(prod.sku, 'new-chai-250g');

      final runs = await repo.fetchAgentRuns();
      expect(runs.length, 1);
      expect(runs.first.actionCards.first.actionId, 'act-po-1');

      final pos = await repo.fetchPurchaseOrders();
      expect(pos.length, 1);
      expect(pos.first.totalCost, 450.0);

      final draftRun = await repo.draftPurchaseOrder(skuName: 'Tata Salt');
      expect(draftRun.intent, 'draft_po');

      final velItem = VelocityItem.fromJson({
        'sku': 'parle-g-200g',
        'name': 'Parle-G 200g',
        'category': 'Snacks',
        'stock': 4,
        'reorder_level': 15,
        'price': 10,
        'cost': 8.2,
        'units_sold_30d': 180,
        'ewma_daily_velocity': 6.4,
        'velocity_class': 'fast',
        'abc_class': 'A',
        'days_of_stock': 0.6,
        'priority_score': 18.5,
        'unit_margin': 2.6,
        'safety_stock': 3.2,
        'supplier_quotes': [
          {'supplier': 'Local Distributor', 'price': 8.5, 'is_ondc': false, 'lead_time_days': 1},
          {'supplier': 'ONDC Direct', 'price': 7.4, 'is_ondc': true, 'lead_time_days': 2},
        ],
      });
      expect(velItem.quoteBestPrice, 7.4);
      expect(velItem.quoteWorstPrice, 8.5);
      expect(velItem.quoteSavingsAmount, closeTo(1.1, 0.01));
      expect(requestsSeen, containsAll(['POST /products', 'GET /agent/runs', 'GET /agent/purchase-orders', 'POST /agent/chat']));
    });

    test('AppConfig runtimeBaseUrlOverride normalizes and resets cleanly', () {
      AppConfig.setRuntimeBaseUrl('http://192.168.1.99:8001/');
      expect(AppConfig.apiBaseUrl, 'http://192.168.1.99:8001');
      AppConfig.setRuntimeBaseUrl('');
      expect(AppConfig.apiBaseUrl, AppConfig.defaultApiBaseUrl);
    });
  });
}
