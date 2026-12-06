import 'package:uuid/uuid.dart';

import '../models/models.dart';
import '../services/api_client.dart';

class KiranaRepository {
  final ApiClient _client;
  final Uuid _uuid;

  KiranaRepository(this._client, {Uuid? uuid}) : _uuid = uuid ?? const Uuid();

  String newIdempotencyKey() => _uuid.v4();

  Future<DashboardSummary> fetchDashboardSummary() async {
    final data = await _client.get('/dashboard/summary') as Map<String, dynamic>;
    return DashboardSummary.fromJson(data);
  }

  Future<List<Product>> fetchProducts() async {
    final data = await _client.get('/products') as List<dynamic>;
    return data.whereType<Map<String, dynamic>>().map(Product.fromJson).toList();
  }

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
    final data = await _client.post('/products', {
      'sku': sku,
      'barcode': barcode,
      'name': name,
      'price': price,
      'cost': cost,
      'stock': stock,
      'reorder_level': reorderLevel,
      'category': category,
      'unit': unit,
    }) as Map<String, dynamic>;
    return Product.fromJson(data);
  }

  Future<List<AgentChatResponse>> fetchAgentRuns({int limit = 20}) async {
    final data = await _client.get('/agent/runs', query: {'limit': limit.toString()}) as Map<String, dynamic>;
    final runs = (data['runs'] as List<dynamic>? ?? const []);
    return runs.whereType<Map<String, dynamic>>().map(AgentChatResponse.fromJson).toList();
  }

  Future<List<PurchaseOrderSummary>> fetchPurchaseOrders({int limit = 20}) async {
    final data = await _client.get('/agent/purchase-orders', query: {'limit': limit.toString()}) as Map<String, dynamic>;
    final pos = (data['purchase_orders'] as List<dynamic>? ?? const []);
    return pos.whereType<Map<String, dynamic>>().map(PurchaseOrderSummary.fromJson).toList();
  }

  Future<AgentChatResponse> draftPurchaseOrder({String? skuName}) async {
    final q = (skuName != null && skuName.isNotEmpty)
        ? 'low stock item $skuName ke liye purchase order draft karo'
        : 'low stock items ke liye purchase order draft karo';
    return sendAgentChat(q);
  }

  Future<InventoryVelocityResponse> fetchInventoryVelocity({int limit = 60, int days = 30}) async {
    final data = await _client.get('/inventory/velocity', query: {
      'limit': limit.toString(),
      'days': days.toString(),
    }) as Map<String, dynamic>;
    return InventoryVelocityResponse.fromJson(data);
  }

  Future<VoiceParseResponse> parseVoice(String utterance) async {
    final data = await _client.post(
      '/voice/parse',
      {'utterance': utterance, 'mode': 'cascade'},
      requestTimeout: const Duration(seconds: 40),
    ) as Map<String, dynamic>;
    return VoiceParseResponse.fromJson(data);
  }

  Future<CheckoutResponse> checkoutCart({
    required List<CartLineItem> items,
    required String paymentMode,
    String? customerId,
    String? idempotencyKey,
  }) async {
    final key = idempotencyKey ?? newIdempotencyKey();
    final data = await _client.post('/sales/checkout', {
      'items': items.map((e) => e.toCheckoutItemJson()).toList(),
      'payment': {'mode': paymentMode},
      if (customerId != null && customerId.isNotEmpty) 'customer_id': customerId,
      'idempotency_key': key,
    }) as Map<String, dynamic>;
    return CheckoutResponse.fromJson(data);
  }

  Future<List<UdhaarCustomer>> fetchCustomers() async {
    final data = await _client.get('/udhaar') as List<dynamic>;
    return data.whereType<Map<String, dynamic>>().map(UdhaarCustomer.fromJson).toList();
  }

  Future<UdhaarCustomer> fetchCustomerDetail(String customerId) async {
    final data = await _client.get('/udhaar/$customerId') as Map<String, dynamic>;
    return UdhaarCustomer.fromJson(data);
  }

  Future<UdhaarCustomer> createCustomer({
    required String name,
    required String phone,
    double creditLimit = 5000.0,
  }) async {
    final data = await _client.post('/udhaar', {
      'name': name,
      'phone': phone,
      'credit_limit': creditLimit,
    }) as Map<String, dynamic>;
    return UdhaarCustomer.fromJson(data);
  }

  Future<Map<String, dynamic>> settleUdhaar({
    required String customerId,
    required double amount,
    String note = 'Partial settlement',
    String? idempotencyKey,
  }) async {
    final key = idempotencyKey ?? newIdempotencyKey();
    final data = await _client.post('/udhaar/$customerId/settle', {
      'amount': amount,
      'note': note,
      'idempotency_key': key,
    }) as Map<String, dynamic>;
    return data;
  }

  Future<AgentChatResponse> sendAgentChat(
    String question, {
    String mode = 'cascade',
  }) async {
    final data = await _client.post(
      '/agent/chat',
      {'question': question, 'mode': mode},
      requestTimeout: const Duration(seconds: 45),
    ) as Map<String, dynamic>;
    return AgentChatResponse.fromJson(data);
  }

  Future<Map<String, dynamic>> confirmAction({
    required String actionId,
    required String confirmationToken,
  }) async {
    final data = await _client.post('/agent/actions/$actionId/confirm', {
      'confirmation_token': confirmationToken,
    }) as Map<String, dynamic>;
    return data;
  }

  Future<DukaanScoreResponse> fetchScore() async {
    final data = await _client.get('/score') as Map<String, dynamic>;
    return DukaanScoreResponse.fromJson(data);
  }

  Future<ScoreSimulationResponse> simulateScore({int targetGain = 40}) async {
    final data = await _client.post('/score/simulate', {
      'target_gain': targetGain,
    }) as Map<String, dynamic>;
    return ScoreSimulationResponse.fromJson(data);
  }

  Future<Map<String, dynamic>> fetchLenderSummary() async {
    final data = await _client.get('/score/lender-summary') as Map<String, dynamic>;
    return data;
  }
}
