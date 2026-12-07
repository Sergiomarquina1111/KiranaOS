import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../config/app_config.dart';
import '../models/models.dart';
import '../repositories/kirana_repository.dart';
import '../services/api_client.dart';

final serverUrlProvider = StateProvider<String>((ref) => AppConfig.apiBaseUrl);

final apiClientProvider = Provider<ApiClient>((ref) {
  final url = ref.watch(serverUrlProvider);
  return ApiClient(baseUrl: url);
});

final kiranaRepositoryProvider = Provider<KiranaRepository>(
  (ref) => KiranaRepository(ref.watch(apiClientProvider)),
);

final dashboardSummaryProvider = FutureProvider<DashboardSummary>((ref) {
  return ref.watch(kiranaRepositoryProvider).fetchDashboardSummary();
});

final inventoryVelocityProvider = FutureProvider<InventoryVelocityResponse>((ref) {
  return ref.watch(kiranaRepositoryProvider).fetchInventoryVelocity();
});

final productsProvider = FutureProvider<List<Product>>((ref) {
  return ref.watch(kiranaRepositoryProvider).fetchProducts();
});

final customersProvider = FutureProvider<List<UdhaarCustomer>>((ref) {
  return ref.watch(kiranaRepositoryProvider).fetchCustomers();
});

final customerDetailProvider = FutureProvider.family<UdhaarCustomer, String>((ref, id) {
  return ref.watch(kiranaRepositoryProvider).fetchCustomerDetail(id);
});

final scoreProvider = FutureProvider<DukaanScoreResponse>((ref) {
  return ref.watch(kiranaRepositoryProvider).fetchScore();
});

final agentRunsProvider = FutureProvider<List<AgentChatResponse>>((ref) {
  return ref.watch(kiranaRepositoryProvider).fetchAgentRuns();
});

final purchaseOrdersProvider = FutureProvider<List<PurchaseOrderSummary>>((ref) {
  return ref.watch(kiranaRepositoryProvider).fetchPurchaseOrders();
});

class CartState {
  final List<CartLineItem> items;
  final String paymentMode; // cash | upi | udhaar
  final String? customerId;
  final String idempotencyKey;
  final bool submitting;
  final String? error;
  final CheckoutResponse? lastCheckout;

  const CartState({
    this.items = const [],
    this.paymentMode = 'cash',
    this.customerId,
    required this.idempotencyKey,
    this.submitting = false,
    this.error,
    this.lastCheckout,
  });

  double get total => items.fold<double>(0.0, (sum, e) => sum + e.lineTotal);
  int get totalUnits => items.fold<int>(0, (sum, e) => sum + e.qty);

  CartState copyWith({
    List<CartLineItem>? items,
    String? paymentMode,
    String? customerId,
    bool clearCustomer = false,
    String? idempotencyKey,
    bool? submitting,
    String? error,
    bool clearError = false,
    CheckoutResponse? lastCheckout,
    bool clearLastCheckout = false,
  }) {
    return CartState(
      items: items ?? this.items,
      paymentMode: paymentMode ?? this.paymentMode,
      customerId: clearCustomer ? null : (customerId ?? this.customerId),
      idempotencyKey: idempotencyKey ?? this.idempotencyKey,
      submitting: submitting ?? this.submitting,
      error: clearError ? null : (error ?? this.error),
      lastCheckout: clearLastCheckout ? null : (lastCheckout ?? this.lastCheckout),
    );
  }
}

class CartNotifier extends StateNotifier<CartState> {
  final KiranaRepository _repo;
  final Ref _ref;

  CartNotifier(this._repo, this._ref)
      : super(CartState(idempotencyKey: _repo.newIdempotencyKey()));

  void addProduct(Product p, {int qty = 1}) {
    final current = [...state.items];
    final idx = current.indexWhere((e) => e.sku == p.sku);
    if (idx >= 0) {
      current[idx] = current[idx].copyWith(qty: current[idx].qty + qty);
    } else {
      current.add(CartLineItem(sku: p.sku, name: p.name, unitPrice: p.price, qty: qty));
    }
    state = state.copyWith(items: current, clearError: true, clearLastCheckout: true);
  }

  void updateQty(String sku, int newQty) {
    final current = [...state.items];
    final idx = current.indexWhere((e) => e.sku == sku);
    if (idx < 0) return;
    if (newQty <= 0) {
      current.removeAt(idx);
    } else {
      current[idx] = current[idx].copyWith(qty: newQty);
    }
    state = state.copyWith(items: current, clearError: true);
  }

  void setPaymentMode(String mode) {
    state = state.copyWith(
      paymentMode: mode,
      clearCustomer: mode != 'udhaar',
      clearError: true,
    );
  }

  void setCustomer(String? customerId) {
    state = state.copyWith(customerId: customerId, clearError: true);
  }

  Future<bool> submitCheckout() async {
    if (state.items.isEmpty) {
      state = state.copyWith(error: 'Cart is empty');
      return false;
    }
    if (state.paymentMode == 'udhaar' && (state.customerId == null || state.customerId!.isEmpty)) {
      state = state.copyWith(error: 'Please select a customer for Udhaar checkout');
      return false;
    }
    state = state.copyWith(submitting: true, clearError: true);
    try {
      final res = await _repo.checkoutCart(
        items: state.items,
        paymentMode: state.paymentMode,
        customerId: state.customerId,
        idempotencyKey: state.idempotencyKey,
      );
      _ref.invalidate(dashboardSummaryProvider);
      _ref.invalidate(productsProvider);
      _ref.invalidate(inventoryVelocityProvider);
      _ref.invalidate(customersProvider);
      _ref.invalidate(scoreProvider);

      state = CartState(
        idempotencyKey: _repo.newIdempotencyKey(),
        lastCheckout: res,
      );
      return true;
    } catch (e) {
      state = state.copyWith(submitting: false, error: e.toString());
      return false;
    }
  }
}

final cartProvider = StateNotifierProvider<CartNotifier, CartState>((ref) {
  return CartNotifier(ref.watch(kiranaRepositoryProvider), ref);
});

class CopilotMessage {
  final String role; // user | assistant
  final String text;
  final AgentChatResponse? run;

  const CopilotMessage({required this.role, required this.text, this.run});

  CopilotMessage copyWith({AgentChatResponse? run}) {
    return CopilotMessage(role: role, text: text, run: run ?? this.run);
  }
}

class CopilotState {
  final List<CopilotMessage> messages;
  final bool loading;
  final String? error;

  const CopilotState({
    this.messages = const [],
    this.loading = false,
    this.error,
  });

  CopilotState copyWith({
    List<CopilotMessage>? messages,
    bool? loading,
    String? error,
    bool clearError = false,
  }) {
    return CopilotState(
      messages: messages ?? this.messages,
      loading: loading ?? this.loading,
      error: clearError ? null : (error ?? this.error),
    );
  }
}

class CopilotNotifier extends StateNotifier<CopilotState> {
  final KiranaRepository _repo;
  final Ref _ref;

  CopilotNotifier(this._repo, this._ref) : super(const CopilotState());

  Future<void> ask(String question) async {
    final q = question.trim();
    if (q.isEmpty) return;
    final nextMessages = [...state.messages, CopilotMessage(role: 'user', text: q)];
    state = state.copyWith(messages: nextMessages, loading: true, clearError: true);
    try {
      final run = await _repo.sendAgentChat(q);
      state = state.copyWith(
        loading: false,
        messages: [
          ...nextMessages,
          CopilotMessage(role: 'assistant', text: run.answer, run: run),
        ],
      );
    } catch (e) {
      state = state.copyWith(loading: false, error: e.toString());
    }
  }

  Future<void> confirmActionCard(String runId, ActionCard card) async {
    state = state.copyWith(clearError: true);
    try {
      await _repo.confirmAction(
        actionId: card.actionId,
        confirmationToken: card.confirmationToken,
      );
      final updated = state.messages.map((m) {
        if (m.run?.runId != runId) return m;
        final cards = m.run!.actionCards
            .map((c) => c.actionId == card.actionId ? c.copyWith(status: 'confirmed') : c)
            .toList();
        return m.copyWith(run: m.run!.copyWith(actionCards: cards));
      }).toList();
      _ref.invalidate(inventoryVelocityProvider);
      _ref.invalidate(productsProvider);
      _ref.invalidate(scoreProvider);
      _ref.invalidate(agentRunsProvider);
      _ref.invalidate(purchaseOrdersProvider);
      state = state.copyWith(messages: updated);
    } catch (e) {
      state = state.copyWith(error: e.toString());
    }
  }
}

final copilotProvider = StateNotifierProvider<CopilotNotifier, CopilotState>((ref) {
  return CopilotNotifier(ref.watch(kiranaRepositoryProvider), ref);
});
