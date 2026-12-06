import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:kirana_os/models/models.dart';
import 'package:kirana_os/repositories/kirana_repository.dart';
import 'package:kirana_os/screens/inventory_screen.dart';
import 'package:kirana_os/screens/sourcing_screen.dart';
import 'package:kirana_os/services/api_client.dart';
import 'package:kirana_os/state/providers.dart';
import 'package:material_ui/material_ui.dart';

class _FakeP1Repo extends KiranaRepository {
  bool addedProduct = false;
  String? draftedForSku;
  String? confirmedActionId;
  bool confirmedPo = false;

  _FakeP1Repo()
      : super(
          ApiClient(
            baseUrl: 'http://localhost:8001',
            httpClient: MockClient((_) async => http.Response('{}', 200)),
            demoMode: true,
          ),
        );

  @override
  Future<InventoryVelocityResponse> fetchInventoryVelocity({int limit = 60, int days = 30}) async {
    const parle = VelocityItem(
      sku: 'parle-g-200g',
      name: 'Parle-G Biscuits 200g',
      category: 'Snacks',
      stock: 4,
      reorderLevel: 15,
      price: 10,
      cost: 8.2,
      unitsSold30d: 180,
      ewmaDailyVelocity: 6.4,
      velocityClass: 'fast',
      abcClass: 'A',
      daysOfStock: 0.6,
      stockoutEta: '2026-12-06',
      urgency: 'critical',
      suggestedReorderQty: 45,
      bestSupplier: 'ONDC Direct',
      bestUnitPrice: 7.4,
      unitMargin: 2.6,
      priorityScore: 26.0,
      safetyStock: 3.8,
      supplierQuotes: [
        SupplierQuote(supplier: 'Local Distributor', price: 8.5, isOndc: false, leadTimeDays: 1),
        SupplierQuote(supplier: 'ONDC Direct', price: 7.4, isOndc: true, leadTimeDays: 2),
      ],
    );
    const truffle = VelocityItem(
      sku: 'imported-truffle-box',
      name: 'Imported Chocolate Truffle Box',
      category: 'Specialty',
      stock: 14,
      reorderLevel: 2,
      price: 450,
      cost: 360,
      unitsSold30d: 0,
      ewmaDailyVelocity: 0.0,
      velocityClass: 'intermittent',
      abcClass: 'C',
      daysOfStock: 999.0,
    );
    return const InventoryVelocityResponse(
      shopId: 'demo-shop',
      totalSkus: 2,
      totalRevenue: 1800,
      abcCounts: {'A': 1, 'B': 0, 'C': 1},
      items: [parle, truffle],
      deadStock: DeadStockSummary(
        inactiveDays: 21,
        deadSkuCount: 1,
        totalDeadStockCapital: 5040,
        items: [
          {'sku': 'imported-truffle-box', 'name': 'Imported Chocolate Truffle Box', 'capital_locked': 5040},
        ],
      ),
      reorderRecommendations: [parle],
    );
  }

  @override
  Future<Product> upsertProduct({
    required String sku,
    required String barcode,
    required String name,
    required double price,
    required double cost,
    required int stock,
    int reorderLevel = 5,
    String category = 'General',
    String unit = 'pc',
  }) async {
    addedProduct = true;
    return Product(
      sku: sku,
      barcode: barcode,
      name: name,
      price: price,
      cost: cost,
      stock: stock,
      reorderLevel: reorderLevel,
      category: category,
      unit: unit,
    );
  }

  @override
  Future<AgentChatResponse> draftPurchaseOrder({String? skuName}) async {
    draftedForSku = skuName ?? 'ALL';
    return const AgentChatResponse(
      runId: 'run-po-1',
      question: 'draft po',
      intent: 'draft_po',
      answer: 'Draft PO prepared.',
      groundedness: GroundednessResult(score: 1.0, totalClaims: 1, groundedClaims: 1, ungroundedClaims: [], passed: true),
      actionCards: [
        ActionCard(
          actionId: 'act-po-99',
          actionType: 'create_purchase_order',
          title: 'Draft PO (1 SKU via ONDC Direct)',
          summary: '45 units totaling Rs 333',
          payload: {},
          confirmationToken: 'tok-po-99',
          expiresAt: 9999999999,
          status: 'draft',
        ),
      ],
      toolTrace: [],
      latencyMs: 20,
    );
  }

  @override
  Future<List<AgentChatResponse>> fetchAgentRuns({int limit = 20}) async => [
        AgentChatResponse(
          runId: 'run-po-1',
          question: 'draft po',
          intent: 'draft_po',
          answer: 'Draft PO ready',
          groundedness: const GroundednessResult(score: 1.0, totalClaims: 1, groundedClaims: 1, ungroundedClaims: [], passed: true),
          actionCards: [
            ActionCard(
              actionId: 'act-po-99',
              actionType: 'create_purchase_order',
              title: 'Draft PO (1 SKU via ONDC Direct)',
              summary: '45 units totaling Rs 333',
              payload: const {},
              confirmationToken: 'tok-po-99',
              expiresAt: 9999999999,
              status: confirmedPo ? 'confirmed' : 'draft',
            ),
          ],
          toolTrace: const [],
          latencyMs: 20,
        ),
      ];

  @override
  Future<List<PurchaseOrderSummary>> fetchPurchaseOrders({int limit = 20}) async => [
        if (confirmedPo)
          const PurchaseOrderSummary(
            id: 'po-confirmed-1',
            supplier: 'ONDC Direct',
            totalCost: 333,
            status: 'confirmed',
            ts: '2026-12-05T12:00:00Z',
            lines: [
              {'sku': 'parle-g-200g', 'qty': 45},
            ],
          ),
      ];

  @override
  Future<Map<String, dynamic>> confirmAction({required String actionId, required String confirmationToken}) async {
    confirmedActionId = actionId;
    confirmedPo = true;
    return {'action_id': actionId, 'status': 'confirmed'};
  }
}

Widget _wrap(_FakeP1Repo repo, Widget child) {
  return ProviderScope(
    overrides: [kiranaRepositoryProvider.overrideWithValue(repo)],
    child: MaterialApp(home: child),
  );
}

void main() {
  testWidgets('Inventory renders velocity chips, ABC badges, dead-stock banner, Add SKU & Restock PO draft', (tester) async {
    final repo = _FakeP1Repo();
    await tester.pumpWidget(_wrap(repo, const InventoryScreen()));
    await tester.pumpAndSettle();

    expect(find.textContaining('DEAD STOCK CAPITAL LOCKED'), findsOneWidget);
    expect(find.textContaining('5,040'), findsOneWidget);
    expect(find.text('ABC A'), findsOneWidget);
    expect(find.text('EWMA 6.40/d'), findsOneWidget);
    expect(find.text('ETA 2026-12-06'), findsOneWidget);

    // Filter by Dead Stock chip (scroll horizontal chip strip right, then tap)
    final chipStrip = find.byWidgetPredicate(
      (w) => w is SingleChildScrollView && w.scrollDirection == Axis.horizontal,
    );
    await tester.drag(chipStrip, const Offset(-250, 0));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Dead Stock'));
    await tester.pumpAndSettle();
    expect(find.text('Imported Chocolate Truffle Box'), findsOneWidget);
    expect(find.text('Parle-G Biscuits 200g'), findsNothing);

    // Scroll back left to All SKUs and draft Restock PO
    await tester.drag(chipStrip, const Offset(250, 0));
    await tester.pumpAndSettle();
    await tester.tap(find.text('All SKUs'));
    await tester.pumpAndSettle();
    await tester.drag(find.byType(ListView), const Offset(0, -150));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Restock PO').first);
    await tester.pumpAndSettle();
    expect(repo.draftedForSku, 'Parle-G Biscuits 200g');
    expect(find.text('Draft PO (1 SKU via ONDC Direct)'), findsOneWidget);

    await tester.tap(find.text('Confirm PO'));
    await tester.pumpAndSettle();
    expect(repo.confirmedActionId, 'act-po-99');

    // Open Add SKU manual form & save new product
    await tester.tap(find.text('Add SKU'));
    await tester.pumpAndSettle();
    await tester.enterText(find.widgetWithText(TextFormField, 'Product Name'), 'Tata Salt 1kg');
    await tester.enterText(find.widgetWithText(TextFormField, 'MRP Price (₹)'), '28');
    await tester.enterText(find.widgetWithText(TextFormField, 'Cost Price (₹)'), '22');
    await tester.drag(find.byType(SingleChildScrollView).last, const Offset(0, -300));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Save SKU'));
    await tester.pumpAndSettle();
    expect(repo.addedProduct, true);
  });

  testWidgets('Sourcing renders quote spread, ranked restock & confirms PO draft with token', (tester) async {
    final repo = _FakeP1Repo();
    await tester.pumpWidget(_wrap(repo, const SourcingScreen()));
    await tester.pumpAndSettle();

    expect(find.textContaining('ONDC SPREAD SAVINGS OPPORTUNITY'), findsOneWidget);
    expect(find.text('Draft PO (1 SKU via ONDC Direct)'), findsOneWidget);

    await tester.drag(find.byType(ListView), const Offset(0, -350));
    await tester.pumpAndSettle();
    expect(find.textContaining('Priority 26.0'), findsOneWidget);
    expect(find.textContaining('Local Distributor'), findsOneWidget);
    expect(find.textContaining('ONDC Direct'), findsWidgets);

    // Scroll back up to confirm the PO draft card
    await tester.drag(find.byType(ListView), const Offset(0, 350));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Confirm Purchase Order'));
    await tester.pumpAndSettle();

    expect(repo.confirmedActionId, 'act-po-99');
    expect(find.text('CONFIRMED'), findsOneWidget);
  });
}
