import '../models/models.dart';

/// Static, in-memory data standing in for the edge device / backend.
/// This is a UI prototype — nothing here is persisted or live.
class MockData {
  MockData._();

  static final DateTime _now = DateTime.now();

  static final List<Transaction> recentTransactions = [
    Transaction(
      id: 't1',
      itemName: 'Parle-G (200g)',
      quantity: 5,
      amount: 50,
      time: _now.subtract(const Duration(minutes: 3)),
    ),
    Transaction(
      id: 't2',
      itemName: 'Maggi Noodles',
      quantity: 1,
      amount: 14,
      time: _now.subtract(const Duration(minutes: 6)),
    ),
    Transaction(
      id: 't3',
      itemName: 'Surf Excel (small)',
      quantity: 2,
      amount: 40,
      time: _now.subtract(const Duration(minutes: 11)),
    ),
    Transaction(
      id: 't4',
      itemName: 'Amul Milk (500ml)',
      quantity: 3,
      amount: 87,
      time: _now.subtract(const Duration(minutes: 18)),
    ),
    Transaction(
      id: 't5',
      itemName: 'Tata Salt (1kg)',
      quantity: 1,
      amount: 28,
      time: _now.subtract(const Duration(minutes: 25)),
    ),
    Transaction(
      id: 't6',
      itemName: 'Colgate (100g)',
      quantity: 1,
      amount: 55,
      time: _now.subtract(const Duration(minutes: 34)),
    ),
  ];

  static double get todaysSales =>
      recentTransactions.fold(0.0, (sum, t) => sum + t.amount) + 4180;

  static final List<UdhaarCustomer> udhaarCustomers = [
    UdhaarCustomer(
      id: 'u1',
      name: 'Sharma Family',
      phone: '+91 98xxxxx210',
      outstanding: 1240,
      lastEntry: _now.subtract(const Duration(days: 2)),
      daysOutstanding: 12,
      entries: [
        UdhaarEntry(note: 'Groceries', amount: 340, date: _now.subtract(const Duration(days: 2))),
        UdhaarEntry(note: 'Atta + Oil', amount: 500, date: _now.subtract(const Duration(days: 9))),
        UdhaarEntry(note: 'Partial payment', amount: 200, date: _now.subtract(const Duration(days: 15)), isPayment: true),
        UdhaarEntry(note: 'Monthly essentials', amount: 600, date: _now.subtract(const Duration(days: 18))),
      ],
    ),
    UdhaarCustomer(
      id: 'u2',
      name: 'Ravi Kumar',
      phone: '+91 98xxxxx044',
      outstanding: 3450,
      lastEntry: _now.subtract(const Duration(days: 38)),
      daysOutstanding: 38,
      entries: [
        UdhaarEntry(note: 'Cooking essentials', amount: 1450, date: _now.subtract(const Duration(days: 38))),
        UdhaarEntry(note: 'Snacks + cold drinks', amount: 2000, date: _now.subtract(const Duration(days: 45))),
      ],
    ),
    UdhaarCustomer(
      id: 'u3',
      name: 'Patil Nivas',
      phone: '+91 98xxxxx778',
      outstanding: 580,
      lastEntry: _now.subtract(const Duration(days: 5)),
      daysOutstanding: 5,
      entries: [
        UdhaarEntry(note: 'Vegetables + bread', amount: 180, date: _now.subtract(const Duration(days: 5))),
        UdhaarEntry(note: 'Rice 5kg', amount: 400, date: _now.subtract(const Duration(days: 8))),
      ],
    ),
    UdhaarCustomer(
      id: 'u4',
      name: 'Ashok Tea Stall',
      phone: '+91 98xxxxx902',
      outstanding: 2100,
      lastEntry: _now.subtract(const Duration(days: 45)),
      daysOutstanding: 45,
      entries: [
        UdhaarEntry(note: 'Sugar + Tea leaves (bulk)', amount: 2100, date: _now.subtract(const Duration(days: 45))),
      ],
    ),
    UdhaarCustomer(
      id: 'u5',
      name: 'Deshmukh Hostel',
      phone: '+91 98xxxxx311',
      outstanding: 210,
      lastEntry: _now.subtract(const Duration(days: 1)),
      daysOutstanding: 1,
      entries: [
        UdhaarEntry(note: 'Bread + eggs', amount: 210, date: _now.subtract(const Duration(days: 1))),
      ],
    ),
  ];

  static double get totalUdhaarOutstanding =>
      udhaarCustomers.fold(0.0, (sum, c) => sum + c.outstanding);

  static final List<InventoryItem> inventory = [
    InventoryItem(name: 'Parle-G (200g)', unitsInStock: 42, unitsSoldLast30d: 180, unitPrice: 10, status: StockStatus.fastMoving),
    InventoryItem(name: 'Amul Milk (500ml)', unitsInStock: 18, unitsSoldLast30d: 240, unitPrice: 29, status: StockStatus.reorder),
    InventoryItem(name: 'Maggi Noodles', unitsInStock: 65, unitsSoldLast30d: 150, unitPrice: 14, status: StockStatus.fastMoving),
    InventoryItem(name: 'Imported Chocolate Box', unitsInStock: 14, unitsSoldLast30d: 1, unitPrice: 220, status: StockStatus.dead),
    InventoryItem(name: 'Scented Candles (set)', unitsInStock: 20, unitsSoldLast30d: 0, unitPrice: 150, status: StockStatus.dead),
    InventoryItem(name: 'Surf Excel (small)', unitsInStock: 30, unitsSoldLast30d: 95, unitPrice: 20, status: StockStatus.fastMoving),
    InventoryItem(name: 'Tata Salt (1kg)', unitsInStock: 8, unitsSoldLast30d: 60, unitPrice: 28, status: StockStatus.reorder),
    InventoryItem(name: 'Premium Cereal Box', unitsInStock: 11, unitsSoldLast30d: 2, unitPrice: 340, status: StockStatus.dead),
  ];

  static double get deadStockCapital => inventory
      .where((i) => i.status == StockStatus.dead)
      .fold(0.0, (sum, i) => sum + i.capitalLocked);

  static final List<SourcingItem> sourcingItems = [
    SourcingItem(
      itemName: 'Parle-G (200g) — carton of 96',
      pack: '1 carton',
      quotes: [
        SourcingQuote(supplierName: 'Local Distributor A', price: 912, isOndc: false),
        SourcingQuote(supplierName: 'Local Distributor B', price: 960, isOndc: false),
        SourcingQuote(supplierName: 'Parle — ONDC Direct', price: 840, isOndc: true, isBestPrice: true),
      ],
    ),
    SourcingItem(
      itemName: 'Surf Excel (small) — carton of 48',
      pack: '1 carton',
      quotes: [
        SourcingQuote(supplierName: 'Local Distributor A', price: 864, isOndc: false),
        SourcingQuote(supplierName: 'HUL — ONDC Direct', price: 792, isOndc: true, isBestPrice: true),
        SourcingQuote(supplierName: 'Local Distributor C', price: 910, isOndc: false),
      ],
    ),
    SourcingItem(
      itemName: 'Tata Salt (1kg) — carton of 20',
      pack: '1 carton',
      quotes: [
        SourcingQuote(supplierName: 'Tata Consumer — ONDC Direct', price: 512, isOndc: true, isBestPrice: true),
        SourcingQuote(supplierName: 'Local Distributor B', price: 560, isOndc: false),
      ],
    ),
  ];

  static final List<ScoreFactor> scoreFactors = [
    ScoreFactor(label: 'Inventory velocity', value: 0.82, detail: 'Consistent 9-day turnover cycle'),
    ScoreFactor(label: 'Udhaar recovery rate', value: 0.74, detail: '74% recovered within 30 days'),
    ScoreFactor(label: 'Payment flow stability', value: 0.88, detail: 'Steady daily volume, low variance'),
    ScoreFactor(label: 'Platform engagement', value: 0.91, detail: 'Daily active use for 94 of last 100 days'),
  ];

  static const int dukaanScore = 742;

  static final List<LoanOffer> loanOffers = [
    LoanOffer(lender: 'Mintifi', amount: 150000, interestRatePct: 14.5, tenure: '12 months'),
    LoanOffer(lender: 'FinAgg', amount: 120000, interestRatePct: 15.2, tenure: '9 months'),
  ];
}
