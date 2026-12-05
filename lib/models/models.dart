class DashboardSummary {
  final String shopId;
  final int salesTodayCount;
  final double salesTodayTotal;
  final double udhaarOutstanding;
  final int overdueCustomersCount;
  final int lowStockCount;
  final int productCount;

  const DashboardSummary({
    required this.shopId,
    required this.salesTodayCount,
    required this.salesTodayTotal,
    required this.udhaarOutstanding,
    required this.overdueCustomersCount,
    required this.lowStockCount,
    required this.productCount,
  });

  factory DashboardSummary.fromJson(Map<String, dynamic> json) {
    return DashboardSummary(
      shopId: (json['shop_id'] ?? '').toString(),
      salesTodayCount: (json['sales_today_count'] as num?)?.toInt() ?? 0,
      salesTodayTotal: (json['sales_today_total'] as num?)?.toDouble() ?? 0.0,
      udhaarOutstanding: (json['udhaar_outstanding'] as num?)?.toDouble() ?? 0.0,
      overdueCustomersCount: (json['overdue_customers_count'] as num?)?.toInt() ?? 0,
      lowStockCount: (json['low_stock_count'] as num?)?.toInt() ?? 0,
      productCount: (json['product_count'] as num?)?.toInt() ?? 0,
    );
  }
}

class SupplierQuote {
  final String supplier;
  final double price;
  final bool isOndc;
  final int leadTimeDays;

  const SupplierQuote({
    required this.supplier,
    required this.price,
    required this.isOndc,
    required this.leadTimeDays,
  });

  factory SupplierQuote.fromJson(Map<String, dynamic> json) {
    return SupplierQuote(
      supplier: (json['supplier'] ?? '').toString(),
      price: (json['price'] as num?)?.toDouble() ?? 0.0,
      isOndc: json['is_ondc'] == true,
      leadTimeDays: (json['lead_time_days'] as num?)?.toInt() ?? 2,
    );
  }
}

class Product {
  final String sku;
  final String barcode;
  final String name;
  final double price;
  final double cost;
  final int stock;
  final int reorderLevel;
  final String category;
  final String unit;
  final List<SupplierQuote> supplierQuotes;

  const Product({
    required this.sku,
    required this.barcode,
    required this.name,
    required this.price,
    required this.cost,
    required this.stock,
    required this.reorderLevel,
    required this.category,
    required this.unit,
    this.supplierQuotes = const [],
  });

  factory Product.fromJson(Map<String, dynamic> json) {
    final quotes = (json['supplier_quotes'] as List<dynamic>? ?? const [])
        .whereType<Map<String, dynamic>>()
        .map(SupplierQuote.fromJson)
        .toList();
    return Product(
      sku: (json['sku'] ?? json['id'] ?? '').toString(),
      barcode: (json['barcode'] ?? json['sku'] ?? '').toString(),
      name: (json['name'] ?? '').toString(),
      price: (json['price'] as num?)?.toDouble() ?? 0.0,
      cost: (json['cost'] as num?)?.toDouble() ?? 0.0,
      stock: (json['stock'] as num?)?.toInt() ?? 0,
      reorderLevel: (json['reorder_level'] as num?)?.toInt() ?? 5,
      category: (json['category'] ?? 'General').toString(),
      unit: (json['unit'] ?? 'pc').toString(),
      supplierQuotes: quotes,
    );
  }
}

class VelocityItem {
  final String sku;
  final String name;
  final String category;
  final int stock;
  final int reorderLevel;
  final double price;
  final double cost;
  final int unitsSold30d;
  final double ewmaDailyVelocity;
  final String velocityClass;
  final String abcClass;
  final double daysOfStock;
  final String? stockoutEta;
  final String? urgency;
  final int? suggestedReorderQty;
  final String? bestSupplier;
  final double? bestUnitPrice;
  final double? unitMargin;
  final double? priorityScore;
  final double? safetyStock;
  final double? reorderPoint;
  final int? leadTimeDays;
  final List<SupplierQuote> supplierQuotes;

  const VelocityItem({
    required this.sku,
    required this.name,
    required this.category,
    required this.stock,
    required this.reorderLevel,
    required this.price,
    required this.cost,
    required this.unitsSold30d,
    required this.ewmaDailyVelocity,
    required this.velocityClass,
    required this.abcClass,
    required this.daysOfStock,
    this.stockoutEta,
    this.urgency,
    this.suggestedReorderQty,
    this.bestSupplier,
    this.bestUnitPrice,
    this.unitMargin,
    this.priorityScore,
    this.safetyStock,
    this.reorderPoint,
    this.leadTimeDays,
    this.supplierQuotes = const [],
  });

  double get quoteBestPrice {
    if (supplierQuotes.isEmpty) return bestUnitPrice ?? cost;
    return supplierQuotes.map((q) => q.price).reduce((a, b) => a < b ? a : b);
  }

  double get quoteWorstPrice {
    if (supplierQuotes.isEmpty) return bestUnitPrice ?? cost;
    return supplierQuotes.map((q) => q.price).reduce((a, b) => a > b ? a : b);
  }

  double get quoteSavingsAmount => (quoteWorstPrice - quoteBestPrice).clamp(0.0, double.infinity);

  factory VelocityItem.fromJson(Map<String, dynamic> json) {
    final quotes = (json['supplier_quotes'] as List<dynamic>? ?? const [])
        .whereType<Map<String, dynamic>>()
        .map(SupplierQuote.fromJson)
        .toList();
    return VelocityItem(
      sku: (json['sku'] ?? '').toString(),
      name: (json['name'] ?? '').toString(),
      category: (json['category'] ?? 'General').toString(),
      stock: (json['stock'] as num?)?.toInt() ?? 0,
      reorderLevel: (json['reorder_level'] as num?)?.toInt() ?? 5,
      price: (json['price'] as num?)?.toDouble() ?? 0.0,
      cost: (json['cost'] as num?)?.toDouble() ?? 0.0,
      unitsSold30d: (json['units_sold_30d'] as num?)?.toInt() ?? 0,
      ewmaDailyVelocity: (json['ewma_daily_velocity'] as num?)?.toDouble() ?? 0.0,
      velocityClass: (json['velocity_class'] ?? 'medium').toString(),
      abcClass: (json['abc_class'] ?? 'C').toString(),
      daysOfStock: (json['days_of_stock'] as num?)?.toDouble() ?? 0.0,
      stockoutEta: json['stockout_eta']?.toString(),
      urgency: json['urgency']?.toString(),
      suggestedReorderQty: (json['suggested_reorder_qty'] as num?)?.toInt(),
      bestSupplier: json['best_supplier']?.toString(),
      bestUnitPrice: (json['best_unit_price'] as num?)?.toDouble(),
      unitMargin: (json['unit_margin'] as num?)?.toDouble(),
      priorityScore: (json['priority_score'] as num?)?.toDouble(),
      safetyStock: (json['safety_stock'] as num?)?.toDouble(),
      reorderPoint: (json['reorder_point'] as num?)?.toDouble(),
      leadTimeDays: (json['lead_time_days'] as num?)?.toInt(),
      supplierQuotes: quotes,
    );
  }
}

class PurchaseOrderSummary {
  final String id;
  final String supplier;
  final double totalCost;
  final String status;
  final String ts;
  final List<Map<String, dynamic>> lines;

  const PurchaseOrderSummary({
    required this.id,
    required this.supplier,
    required this.totalCost,
    required this.status,
    required this.ts,
    this.lines = const [],
  });

  factory PurchaseOrderSummary.fromJson(Map<String, dynamic> json) {
    return PurchaseOrderSummary(
      id: (json['id'] ?? '').toString(),
      supplier: (json['supplier'] ?? 'ONDC Direct').toString(),
      totalCost: (json['total_cost'] as num?)?.toDouble() ?? 0.0,
      status: (json['status'] ?? 'confirmed').toString(),
      ts: (json['ts'] ?? '').toString(),
      lines: (json['lines'] as List<dynamic>? ?? const [])
          .whereType<Map<String, dynamic>>()
          .toList(),
    );
  }
}

class DeadStockSummary {
  final int inactiveDays;
  final int deadSkuCount;
  final double totalDeadStockCapital;
  final List<Map<String, dynamic>> items;

  const DeadStockSummary({
    required this.inactiveDays,
    required this.deadSkuCount,
    required this.totalDeadStockCapital,
    required this.items,
  });

  factory DeadStockSummary.fromJson(Map<String, dynamic> json) {
    return DeadStockSummary(
      inactiveDays: (json['inactive_days'] as num?)?.toInt() ?? 21,
      deadSkuCount: (json['dead_sku_count'] as num?)?.toInt() ?? 0,
      totalDeadStockCapital: (json['total_dead_stock_capital'] as num?)?.toDouble() ?? 0.0,
      items: (json['items'] as List<dynamic>? ?? const [])
          .whereType<Map<String, dynamic>>()
          .toList(),
    );
  }
}

class InventoryVelocityResponse {
  final String shopId;
  final int totalSkus;
  final double totalRevenue;
  final Map<String, int> abcCounts;
  final List<VelocityItem> items;
  final DeadStockSummary deadStock;
  final List<VelocityItem> reorderRecommendations;

  const InventoryVelocityResponse({
    required this.shopId,
    required this.totalSkus,
    required this.totalRevenue,
    required this.abcCounts,
    required this.items,
    required this.deadStock,
    required this.reorderRecommendations,
  });

  factory InventoryVelocityResponse.fromJson(Map<String, dynamic> json) {
    final abcRaw = json['abc_counts'] as Map<String, dynamic>? ?? const {};
    return InventoryVelocityResponse(
      shopId: (json['shop_id'] ?? '').toString(),
      totalSkus: (json['total_skus'] as num?)?.toInt() ?? 0,
      totalRevenue: (json['total_revenue'] as num?)?.toDouble() ?? 0.0,
      abcCounts: abcRaw.map((k, v) => MapEntry(k, (v as num).toInt())),
      items: (json['items'] as List<dynamic>? ?? const [])
          .whereType<Map<String, dynamic>>()
          .map(VelocityItem.fromJson)
          .toList(),
      deadStock: DeadStockSummary.fromJson(json['dead_stock'] as Map<String, dynamic>? ?? const {}),
      reorderRecommendations: (json['reorder_recommendations'] as List<dynamic>? ?? const [])
          .whereType<Map<String, dynamic>>()
          .map(VelocityItem.fromJson)
          .toList(),
    );
  }
}

class CartLineItem {
  final String sku;
  final String name;
  final double unitPrice;
  final int qty;

  const CartLineItem({
    required this.sku,
    required this.name,
    required this.unitPrice,
    required this.qty,
  });

  double get lineTotal => unitPrice * qty;

  CartLineItem copyWith({String? sku, String? name, double? unitPrice, int? qty}) {
    return CartLineItem(
      sku: sku ?? this.sku,
      name: name ?? this.name,
      unitPrice: unitPrice ?? this.unitPrice,
      qty: qty ?? this.qty,
    );
  }

  Map<String, dynamic> toCheckoutItemJson() => {'sku': sku, 'qty': qty};
}

class CheckoutResponse {
  final String id;
  final double total;
  final String paymentMode;
  final String? customerId;
  final String? upiUri;
  final String idempotencyKey;
  final double? newUdhaarBalance;
  final String ts;

  const CheckoutResponse({
    required this.id,
    required this.total,
    required this.paymentMode,
    required this.idempotencyKey,
    required this.ts,
    this.customerId,
    this.upiUri,
    this.newUdhaarBalance,
  });

  factory CheckoutResponse.fromJson(Map<String, dynamic> json) {
    final payment = json['payment'] as Map<String, dynamic>? ?? const {};
    return CheckoutResponse(
      id: (json['id'] ?? '').toString(),
      total: (json['total'] as num?)?.toDouble() ?? 0.0,
      paymentMode: (payment['mode'] ?? json['payment_mode'] ?? 'cash').toString(),
      customerId: json['customer_id']?.toString(),
      upiUri: json['upi_uri']?.toString(),
      idempotencyKey: (json['idempotency_key'] ?? '').toString(),
      newUdhaarBalance: (json['new_udhaar_balance'] as num?)?.toDouble(),
      ts: (json['ts'] ?? '').toString(),
    );
  }
}

class VoiceParsedItem {
  final String sku;
  final String name;
  final int qty;
  final double unitPrice;
  final double confidence;
  final String rawFragment;

  const VoiceParsedItem({
    required this.sku,
    required this.name,
    required this.qty,
    required this.unitPrice,
    required this.confidence,
    this.rawFragment = '',
  });

  double get lineTotal => unitPrice * qty;

  VoiceParsedItem copyWith({String? sku, String? name, int? qty, double? unitPrice, double? confidence}) {
    return VoiceParsedItem(
      sku: sku ?? this.sku,
      name: name ?? this.name,
      qty: qty ?? this.qty,
      unitPrice: unitPrice ?? this.unitPrice,
      confidence: confidence ?? this.confidence,
      rawFragment: rawFragment,
    );
  }

  factory VoiceParsedItem.fromJson(Map<String, dynamic> json) {
    return VoiceParsedItem(
      sku: (json['sku'] ?? '').toString(),
      name: (json['name'] ?? json['sku'] ?? '').toString(),
      qty: (json['qty'] as num?)?.toInt() ?? 1,
      unitPrice: (json['unit_price'] as num?)?.toDouble() ?? (json['price'] as num?)?.toDouble() ?? 0.0,
      confidence: (json['confidence'] as num?)?.toDouble() ?? 1.0,
      rawFragment: (json['raw_fragment'] ?? '').toString(),
    );
  }
}

class VoiceParseResponse {
  final List<VoiceParsedItem> items;
  final String? customerId;
  final String? customerName;
  final String paymentMode;
  final List<String> unresolvedFragments;
  final String tierUsed;
  final double confidence;
  final bool fallbackUsed;
  final double latencyMs;

  const VoiceParseResponse({
    required this.items,
    required this.paymentMode,
    required this.unresolvedFragments,
    required this.tierUsed,
    required this.confidence,
    required this.fallbackUsed,
    required this.latencyMs,
    this.customerId,
    this.customerName,
  });

  factory VoiceParseResponse.fromJson(Map<String, dynamic> json) {
    final items = (json['items'] as List<dynamic>? ?? const [])
        .whereType<Map<String, dynamic>>()
        .map(VoiceParsedItem.fromJson)
        .toList();
    final unresolved = (json['unresolved_fragments'] as List<dynamic>? ?? const [])
        .map((e) => e.toString())
        .toList();
    final meta = json['meta'] as Map<String, dynamic>? ?? const {};
    return VoiceParseResponse(
      items: items,
      customerId: json['customer_id']?.toString(),
      customerName: json['customer_name']?.toString(),
      paymentMode: (json['payment_mode'] ?? 'cash').toString(),
      unresolvedFragments: unresolved,
      tierUsed: (json['tier_used'] ?? meta['tier_used'] ?? 'tier1').toString(),
      confidence: (json['confidence'] as num?)?.toDouble() ?? (meta['confidence'] as num?)?.toDouble() ?? 0.0,
      fallbackUsed: json['fallback_used'] == true || meta['used_fallback'] == true,
      latencyMs: (json['latency_ms'] as num?)?.toDouble() ?? (meta['latency_ms'] as num?)?.toDouble() ?? 0.0,
    );
  }
}

class UdhaarEntry {
  final String id;
  final String type;
  final String note;
  final double amount;
  final DateTime date;

  const UdhaarEntry({
    required this.id,
    required this.type,
    required this.note,
    required this.amount,
    required this.date,
  });

  bool get isPayment => type == 'settlement';

  factory UdhaarEntry.fromJson(Map<String, dynamic> json) {
    return UdhaarEntry(
      id: (json['id'] ?? '').toString(),
      type: (json['type'] ?? 'credit').toString(),
      note: (json['note'] ?? '').toString(),
      amount: (json['amount'] as num?)?.toDouble() ?? 0.0,
      date: DateTime.tryParse((json['ts'] ?? '').toString()) ?? DateTime.now(),
    );
  }
}

class UdhaarCustomer {
  final String id;
  final String name;
  final String phone;
  final double balance;
  final double creditLimit;
  final int daysOutstanding;
  final bool isOverdue;
  final DateTime? lastEntry;
  final List<UdhaarEntry> entries;

  const UdhaarCustomer({
    required this.id,
    required this.name,
    required this.phone,
    required this.balance,
    required this.creditLimit,
    required this.daysOutstanding,
    required this.isOverdue,
    this.lastEntry,
    this.entries = const [],
  });

  String get agingBucket {
    if (daysOutstanding <= 7) return '0-7d';
    if (daysOutstanding <= 30) return '8-30d';
    return '30+d';
  }

  factory UdhaarCustomer.fromJson(Map<String, dynamic> json) {
    final days = (json['days_outstanding'] as num?)?.toInt() ?? 0;
    final entries = (json['entries'] as List<dynamic>? ?? const [])
        .whereType<Map<String, dynamic>>()
        .map(UdhaarEntry.fromJson)
        .toList();
    return UdhaarCustomer(
      id: (json['id'] ?? json['customer_id'] ?? '').toString(),
      name: (json['name'] ?? '').toString(),
      phone: (json['phone'] ?? '').toString(),
      balance: (json['balance'] as num?)?.toDouble() ?? 0.0,
      creditLimit: (json['credit_limit'] as num?)?.toDouble() ?? 5000.0,
      daysOutstanding: days,
      isOverdue: json['is_overdue'] == true || days > 30,
      lastEntry: DateTime.tryParse((json['last_entry_ts'] ?? '').toString()),
      entries: entries,
    );
  }
}

class ActionCard {
  final String actionId;
  final String actionType;
  final String title;
  final String summary;
  final Map<String, dynamic> payload;
  final String confirmationToken;
  final int expiresAt;
  final String status;

  const ActionCard({
    required this.actionId,
    required this.actionType,
    required this.title,
    required this.summary,
    required this.payload,
    required this.confirmationToken,
    required this.expiresAt,
    required this.status,
  });

  ActionCard copyWith({String? status}) {
    return ActionCard(
      actionId: actionId,
      actionType: actionType,
      title: title,
      summary: summary,
      payload: payload,
      confirmationToken: confirmationToken,
      expiresAt: expiresAt,
      status: status ?? this.status,
    );
  }

  factory ActionCard.fromJson(Map<String, dynamic> json) {
    return ActionCard(
      actionId: (json['action_id'] ?? '').toString(),
      actionType: (json['action_type'] ?? '').toString(),
      title: (json['title'] ?? '').toString(),
      summary: (json['summary'] ?? '').toString(),
      payload: Map<String, dynamic>.from(json['payload'] as Map? ?? const {}),
      confirmationToken: (json['confirmation_token'] ?? '').toString(),
      expiresAt: (json['expires_at'] as num?)?.toInt() ?? 0,
      status: (json['status'] ?? 'draft').toString(),
    );
  }
}

class AgentToolTraceStep {
  final String tool;
  final String kind;
  final Map<String, dynamic> args;
  final Map<String, dynamic> result;
  final double latencyMs;

  const AgentToolTraceStep({
    required this.tool,
    required this.kind,
    required this.args,
    required this.result,
    required this.latencyMs,
  });

  factory AgentToolTraceStep.fromJson(Map<String, dynamic> json) {
    return AgentToolTraceStep(
      tool: (json['tool'] ?? '').toString(),
      kind: (json['kind'] ?? 'read').toString(),
      args: Map<String, dynamic>.from(json['args'] as Map? ?? const {}),
      result: Map<String, dynamic>.from(json['result'] as Map? ?? const {}),
      latencyMs: (json['latency_ms'] as num?)?.toDouble() ?? 0.0,
    );
  }
}

class GroundednessResult {
  final double score;
  final int totalClaims;
  final int groundedClaims;
  final List<String> ungroundedClaims;
  final bool passed;

  const GroundednessResult({
    required this.score,
    required this.totalClaims,
    required this.groundedClaims,
    required this.ungroundedClaims,
    required this.passed,
  });

  factory GroundednessResult.fromJson(Map<String, dynamic> json) {
    return GroundednessResult(
      score: (json['score'] as num?)?.toDouble() ?? 1.0,
      totalClaims: (json['total_claims'] as num?)?.toInt() ?? 0,
      groundedClaims: (json['grounded_claims'] as num?)?.toInt() ?? 0,
      ungroundedClaims: (json['ungrounded_claims'] as List<dynamic>? ?? const [])
          .map((e) => e.toString())
          .toList(),
      passed: json['passed'] != false,
    );
  }
}

class AgentChatResponse {
  final String runId;
  final String question;
  final String intent;
  final String answer;
  final GroundednessResult groundedness;
  final List<ActionCard> actionCards;
  final List<AgentToolTraceStep> toolTrace;
  final double latencyMs;

  const AgentChatResponse({
    required this.runId,
    required this.question,
    required this.intent,
    required this.answer,
    required this.groundedness,
    required this.actionCards,
    required this.toolTrace,
    required this.latencyMs,
  });

  AgentChatResponse copyWith({List<ActionCard>? actionCards}) {
    return AgentChatResponse(
      runId: runId,
      question: question,
      intent: intent,
      answer: answer,
      groundedness: groundedness,
      actionCards: actionCards ?? this.actionCards,
      toolTrace: toolTrace,
      latencyMs: latencyMs,
    );
  }

  factory AgentChatResponse.fromJson(Map<String, dynamic> json) {
    return AgentChatResponse(
      runId: (json['run_id'] ?? json['id'] ?? '').toString(),
      question: (json['question'] ?? '').toString(),
      intent: (json['intent'] ?? 'daily_brief').toString(),
      answer: (json['answer'] ?? '').toString(),
      groundedness: GroundednessResult.fromJson(
        json['groundedness'] as Map<String, dynamic>? ?? const {},
      ),
      actionCards: (json['action_cards'] as List<dynamic>? ?? const [])
          .whereType<Map<String, dynamic>>()
          .map(ActionCard.fromJson)
          .toList(),
      toolTrace: (json['tool_trace'] as List<dynamic>? ?? const [])
          .whereType<Map<String, dynamic>>()
          .map(AgentToolTraceStep.fromJson)
          .toList(),
      latencyMs: (json['latency_ms'] as num?)?.toDouble() ?? 0.0,
    );
  }
}

class ScoreFactor {
  final String key;
  final String name;
  final String reasonCode;
  final double weight;
  final double healthRatio;
  final int points;
  final int minPoints;
  final int maxPoints;
  final String detail;

  const ScoreFactor({
    required this.key,
    required this.name,
    required this.reasonCode,
    required this.weight,
    required this.healthRatio,
    required this.points,
    required this.minPoints,
    required this.maxPoints,
    required this.detail,
  });

  factory ScoreFactor.fromJson(Map<String, dynamic> json) {
    return ScoreFactor(
      key: (json['key'] ?? '').toString(),
      name: (json['name'] ?? '').toString(),
      reasonCode: (json['reason_code'] ?? '').toString(),
      weight: (json['weight'] as num?)?.toDouble() ?? 0.0,
      healthRatio: (json['health_ratio'] as num?)?.toDouble() ?? 0.0,
      points: (json['points'] as num?)?.toInt() ?? 0,
      minPoints: (json['min_points'] as num?)?.toInt() ?? 0,
      maxPoints: (json['max_points'] as num?)?.toInt() ?? 100,
      detail: (json['detail'] ?? '').toString(),
    );
  }
}

class DukaanScoreResponse {
  final String shopId;
  final int score;
  final int minScore;
  final int maxScore;
  final String band;
  final bool reconciled;
  final Map<String, dynamic> metrics;
  final List<ScoreFactor> factors;

  const DukaanScoreResponse({
    required this.shopId,
    required this.score,
    required this.minScore,
    required this.maxScore,
    required this.band,
    required this.reconciled,
    required this.metrics,
    required this.factors,
  });

  factory DukaanScoreResponse.fromJson(Map<String, dynamic> json) {
    return DukaanScoreResponse(
      shopId: (json['shop_id'] ?? '').toString(),
      score: (json['score'] as num?)?.toInt() ?? 300,
      minScore: (json['min_score'] as num?)?.toInt() ?? 300,
      maxScore: (json['max_score'] as num?)?.toInt() ?? 900,
      band: (json['band'] ?? 'Fair').toString(),
      reconciled: json['reconciled'] == true,
      metrics: Map<String, dynamic>.from(json['metrics'] as Map? ?? const {}),
      factors: (json['factors'] as List<dynamic>? ?? const [])
          .whereType<Map<String, dynamic>>()
          .map(ScoreFactor.fromJson)
          .toList(),
    );
  }
}

class CounterfactualAction {
  final String type;
  final String label;
  final int stepGain;
  final double stepCostRs;

  const CounterfactualAction({
    required this.type,
    required this.label,
    required this.stepGain,
    required this.stepCostRs,
  });

  factory CounterfactualAction.fromJson(Map<String, dynamic> json) {
    return CounterfactualAction(
      type: (json['type'] ?? '').toString(),
      label: (json['label'] ?? '').toString(),
      stepGain: (json['step_gain'] as num?)?.toInt() ?? 0,
      stepCostRs: (json['step_cost_rs'] as num?)?.toDouble() ?? 0.0,
    );
  }
}

class ScoreSimulationResponse {
  final bool feasible;
  final int targetGain;
  final int achievedGain;
  final int currentScore;
  final int projectedScore;
  final double totalCostRs;
  final List<CounterfactualAction> selectedActions;
  final String? reason;

  const ScoreSimulationResponse({
    required this.feasible,
    required this.targetGain,
    required this.achievedGain,
    required this.currentScore,
    required this.projectedScore,
    required this.totalCostRs,
    required this.selectedActions,
    this.reason,
  });

  factory ScoreSimulationResponse.fromJson(Map<String, dynamic> json) {
    return ScoreSimulationResponse(
      feasible: json['feasible'] == true,
      targetGain: (json['target_gain'] as num?)?.toInt() ?? 40,
      achievedGain: (json['achieved_gain'] as num?)?.toInt() ?? (json['delta'] as num?)?.toInt() ?? 0,
      currentScore: (json['current_score'] as num?)?.toInt() ?? 300,
      projectedScore: (json['projected_score'] as num?)?.toInt() ?? 300,
      totalCostRs: (json['total_cost_rs'] as num?)?.toDouble() ?? 0.0,
      selectedActions: (json['selected_actions'] as List<dynamic>? ?? const [])
          .whereType<Map<String, dynamic>>()
          .map(CounterfactualAction.fromJson)
          .toList(),
      reason: json['reason']?.toString(),
    );
  }
}
