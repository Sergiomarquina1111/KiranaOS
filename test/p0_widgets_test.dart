import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:kirana_os/models/models.dart';
import 'package:kirana_os/repositories/kirana_repository.dart';
import 'package:kirana_os/screens/copilot_chat_screen.dart';
import 'package:kirana_os/screens/lending_screen.dart';
import 'package:kirana_os/screens/pos_checkout_screen.dart';
import 'package:kirana_os/screens/udhaar_customer_detail_screen.dart';
import 'package:kirana_os/screens/udhaar_screen.dart';
import 'package:kirana_os/screens/voice_capture_screen.dart';
import 'package:kirana_os/services/api_client.dart';
import 'package:kirana_os/state/providers.dart';

class _FakeRepo extends KiranaRepository {
  bool confirmedAction = false;
  bool settledUdhaar = false;
  String? lastCheckoutIdemKey;
  int simulatedCalls = 0;

  _FakeRepo()
      : super(
          ApiClient(
            baseUrl: 'http://localhost:8000',
            httpClient: MockClient((_) async => http.Response('{}', 200)),
            demoMode: true,
          ),
        );

  @override
  Future<List<Product>> fetchProducts() async => const [
        Product(
          sku: 'parle-g-200g',
          barcode: '8901',
          name: 'Parle-G 200g',
          price: 10,
          cost: 8,
          stock: 20,
          reorderLevel: 5,
          category: 'Snacks',
          unit: 'pkt',
        ),
        Product(
          sku: 'maggi-70g',
          barcode: '8902',
          name: 'Maggi 70g',
          price: 14,
          cost: 11,
          stock: 15,
          reorderLevel: 5,
          category: 'Noodles',
          unit: 'pkt',
        ),
      ];

  @override
  Future<CheckoutResponse> checkoutCart({
    required List<CartLineItem> items,
    required String paymentMode,
    String? customerId,
    String? idempotencyKey,
  }) async {
    lastCheckoutIdemKey = idempotencyKey ?? newIdempotencyKey();
    final total = items.fold<double>(0, (s, e) => s + e.lineTotal);
    return CheckoutResponse(
      id: 'sale-99',
      total: total,
      paymentMode: paymentMode,
      idempotencyKey: lastCheckoutIdemKey!,
      ts: '2026-12-05T10:00:00Z',
    );
  }

  @override
  Future<VoiceParseResponse> parseVoice(String utterance) async => const VoiceParseResponse(
        items: [
          VoiceParsedItem(sku: 'parle-g-200g', name: 'Parle-G 200g', qty: 2, unitPrice: 10, confidence: 0.95),
        ],
        paymentMode: 'cash',
        unresolvedFragments: [],
        tierUsed: 'tier1',
        confidence: 0.95,
        fallbackUsed: false,
        latencyMs: 32,
      );

  @override
  Future<List<UdhaarCustomer>> fetchCustomers() async => [
        const UdhaarCustomer(
          id: 'ravi-kumar',
          name: 'Ravi Kumar',
          phone: '9811100044',
          balance: 1500,
          creditLimit: 5000,
          daysOutstanding: 38,
          isOverdue: true,
        ),
      ];

  @override
  Future<UdhaarCustomer> fetchCustomerDetail(String customerId) async => const UdhaarCustomer(
        id: 'ravi-kumar',
        name: 'Ravi Kumar',
        phone: '9811100044',
        balance: 1500,
        creditLimit: 5000,
        daysOutstanding: 38,
        isOverdue: true,
      );

  @override
  Future<Map<String, dynamic>> settleUdhaar({
    required String customerId,
    required double amount,
    String note = 'Partial settlement',
    String? idempotencyKey,
  }) async {
    settledUdhaar = true;
    return {'new_balance': 1500 - amount};
  }

  @override
  Future<AgentChatResponse> sendAgentChat(String question, {String mode = 'cascade'}) async =>
      const AgentChatResponse(
        runId: 'run-123',
        question: 'reorder',
        intent: 'draft_po',
        answer: 'Draft PO prepared.',
        groundedness: GroundednessResult(score: 1.0, totalClaims: 1, groundedClaims: 1, ungroundedClaims: [], passed: true),
        actionCards: [
          ActionCard(
            actionId: 'act-1',
            actionType: 'create_purchase_order',
            title: 'Draft PO (2 SKUs)',
            summary: 'Rs 1200 via ONDC Direct',
            payload: {},
            confirmationToken: 'tok-abc',
            expiresAt: 9999999999,
            status: 'draft',
          ),
        ],
        toolTrace: [
          AgentToolTraceStep(tool: 'get_stockout_forecast', kind: 'read', args: {}, result: {'at_risk_count': 2}, latencyMs: 12),
        ],
        latencyMs: 25,
      );

  @override
  Future<Map<String, dynamic>> confirmAction({required String actionId, required String confirmationToken}) async {
    confirmedAction = true;
    return {'status': 'confirmed', 'action_id': actionId};
  }

  @override
  Future<DukaanScoreResponse> fetchScore() async => const DukaanScoreResponse(
        shopId: 'demo-shop',
        score: 753,
        minScore: 300,
        maxScore: 900,
        band: 'Prime',
        reconciled: true,
        metrics: {'revenue_30d': 52000},
        factors: [
          ScoreFactor(
            key: 'turnover_velocity',
            name: 'Inventory Turnover Velocity',
            reasonCode: 'ACTIVE_SKU_VELOCITY',
            weight: 0.25,
            healthRatio: 0.85,
            points: 202,
            minPoints: 75,
            maxPoints: 225,
            detail: '48/60 SKUs sold',
          ),
        ],
      );

  @override
  Future<ScoreSimulationResponse> simulateScore({int targetGain = 40}) async {
    simulatedCalls += 1;
    return const ScoreSimulationResponse(
      feasible: true,
      targetGain: 40,
      achievedGain: 44,
      currentScore: 753,
      projectedScore: 797,
      totalCostRs: 950,
      selectedActions: [
        CounterfactualAction(type: 'recover_udhaar', label: 'Recover Ravi Kumar balance', stepGain: 44, stepCostRs: 950),
      ],
    );
  }
}

Widget _wrap(_FakeRepo repo, Widget child) {
  return ProviderScope(
    overrides: [kiranaRepositoryProvider.overrideWithValue(repo)],
    child: MaterialApp(home: child),
  );
}

void main() {
  testWidgets('POS cart updates totals and submits checkout with idempotency_key', (tester) async {
    final repo = _FakeRepo();
    await tester.pumpWidget(_wrap(repo, const PosCheckoutScreen()));
    await tester.pumpAndSettle();

    await tester.tap(find.text('+ Add').first);
    await tester.pumpAndSettle();
    expect(find.text('CART (1 ITEMS)'), findsOneWidget);

    await tester.tap(find.text('Complete Sale · ₹10'));
    await tester.pumpAndSettle();
    expect(repo.lastCheckoutIdemKey, isNotNull);
    expect(find.textContaining('Bill Confirmed'), findsOneWidget);
  });

  testWidgets('Voice screen parses Hinglish utterance, edits qty chip, and checks out', (tester) async {
    final repo = _FakeRepo();
    await tester.pumpWidget(_wrap(repo, const VoiceCaptureScreen()));
    await tester.pumpAndSettle();

    await tester.enterText(find.byType(TextField), '2 parle g');
    await tester.tap(find.text('Parse Order'));
    await tester.pumpAndSettle();

    await tester.drag(find.byType(ListView), const Offset(0, -250));
    await tester.pumpAndSettle();

    expect(find.textContaining('TIER1'), findsOneWidget);
    await tester.tap(find.byIcon(Icons.add_circle_outline));
    await tester.pumpAndSettle();

    await tester.drag(find.byType(ListView), const Offset(0, -250));
    await tester.pumpAndSettle();
    expect(find.text('One-Tap Checkout · ₹30'), findsOneWidget);
    await tester.tap(find.text('One-Tap Checkout · ₹30'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Sale confirmed'), findsOneWidget);
  });

  testWidgets('Copilot renders action card, confirms token, and toggles reasoning trace', (tester) async {
    final repo = _FakeRepo();
    await tester.pumpWidget(_wrap(repo, const CopilotChatScreen()));
    await tester.pumpAndSettle();

    await tester.tap(find.text('kaunsa maal kal tak khatam hoga?'));
    await tester.pumpAndSettle();

    expect(find.text('Draft PO (2 SKUs)'), findsOneWidget);
    await tester.tap(find.text('Show reasoning trace (1 tools)'));
    await tester.pumpAndSettle();
    expect(find.textContaining('get_stockout_forecast'), findsOneWidget);

    await tester.tap(find.text('Confirm & Execute'));
    await tester.pumpAndSettle();
    expect(repo.confirmedAction, true);
    expect(find.text('Confirmed'), findsOneWidget);
  });

  testWidgets('Lending score shows 300-900 gauge, reason codes, and runs simulation', (tester) async {
    final repo = _FakeRepo();
    await tester.pumpWidget(_wrap(repo, const LendingScreen()));
    await tester.pumpAndSettle();

    expect(find.text('753'), findsOneWidget);
    expect(find.text('ACTIVE_SKU_VELOCITY'), findsOneWidget);

    await tester.tap(find.text('Improve +40 pts'));
    await tester.pumpAndSettle();
    expect(repo.simulatedCalls, 1);
    expect(find.textContaining('Path to 797 (+44 pts)'), findsOneWidget);
  });

  testWidgets('Udhaar lists aging filters and records partial settlement', (tester) async {
    final repo = _FakeRepo();
    await tester.pumpWidget(_wrap(repo, const UdhaarScreen()));
    await tester.pumpAndSettle();

    expect(find.text('30+d Overdue'), findsOneWidget);
    await tester.tap(find.text('Ravi Kumar'));
    await tester.pumpAndSettle();

    expect(find.byType(UdhaarCustomerDetailScreen), findsOneWidget);
    await tester.tap(find.text('Settle Part/Full'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Save Settlement'));
    await tester.pumpAndSettle();
    expect(repo.settledUdhaar, true);
  });
}
