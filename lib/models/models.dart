/// A single voice-captured transaction line item.
class Transaction {
  final String id;
  final String itemName;
  final int quantity;
  final double amount;
  final DateTime time;
  final bool viaVoice;

  const Transaction({
    required this.id,
    required this.itemName,
    required this.quantity,
    required this.amount,
    required this.time,
    this.viaVoice = true,
  });
}

/// A Udhaar (informal credit) customer and their running balance.
class UdhaarCustomer {
  final String id;
  final String name;
  final String phone;
  final double outstanding;
  final DateTime lastEntry;
  final int daysOutstanding;
  final List<UdhaarEntry> entries;

  const UdhaarCustomer({
    required this.id,
    required this.name,
    required this.phone,
    required this.outstanding,
    required this.lastEntry,
    required this.daysOutstanding,
    this.entries = const [],
  });

  bool get isOverdue => daysOutstanding > 30;
}

class UdhaarEntry {
  final String note;
  final double amount;
  final DateTime date;
  final bool isPayment;

  const UdhaarEntry({
    required this.note,
    required this.amount,
    required this.date,
    this.isPayment = false,
  });
}

enum StockStatus { fastMoving, slowMoving, dead, reorder }

/// An inventory SKU with movement classification.
class InventoryItem {
  final String name;
  final int unitsInStock;
  final int unitsSoldLast30d;
  final double unitPrice;
  final StockStatus status;

  const InventoryItem({
    required this.name,
    required this.unitsInStock,
    required this.unitsSoldLast30d,
    required this.unitPrice,
    required this.status,
  });

  double get capitalLocked => unitsInStock * unitPrice;
}

/// A distributor price quote for the same SKU, used in the ONDC sourcing
/// comparison screen.
class SourcingQuote {
  final String supplierName;
  final double price;
  final bool isOndc;
  final bool isBestPrice;

  const SourcingQuote({
    required this.supplierName,
    required this.price,
    required this.isOndc,
    this.isBestPrice = false,
  });
}

class SourcingItem {
  final String itemName;
  final String pack;
  final List<SourcingQuote> quotes;

  const SourcingItem({
    required this.itemName,
    required this.pack,
    required this.quotes,
  });

  double get bestPrice =>
      quotes.map((q) => q.price).reduce((a, b) => a < b ? a : b);

  double get worstPrice =>
      quotes.map((q) => q.price).reduce((a, b) => a > b ? a : b);

  double get savingsPct => ((worstPrice - bestPrice) / worstPrice) * 100;
}

/// A component that feeds the Dukaan Score.
class ScoreFactor {
  final String label;
  final double value; // 0..1
  final String detail;

  const ScoreFactor({
    required this.label,
    required this.value,
    required this.detail,
  });
}

class LoanOffer {
  final String lender;
  final double amount;
  final double interestRatePct;
  final String tenure;

  const LoanOffer({
    required this.lender,
    required this.amount,
    required this.interestRatePct,
    required this.tenure,
  });
}
