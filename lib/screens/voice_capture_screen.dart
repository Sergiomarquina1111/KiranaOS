import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:speech_to_text/speech_to_text.dart';

import '../models/models.dart';
import '../state/providers.dart';
import '../theme/app_theme.dart';
import '../widgets/stat_card.dart';

class VoiceCaptureScreen extends ConsumerStatefulWidget {
  const VoiceCaptureScreen({super.key});

  @override
  ConsumerState<VoiceCaptureScreen> createState() => _VoiceCaptureScreenState();
}

class _VoiceCaptureScreenState extends ConsumerState<VoiceCaptureScreen> {
  final SpeechToText _speech = SpeechToText();
  final TextEditingController _utteranceCtrl = TextEditingController();

  bool _speechReady = false;
  bool _listening = false;
  bool _parsing = false;
  bool _checkingOut = false;
  String _localeId = 'hi_IN';
  String? _error;
  String? _successMsg;

  VoiceParseResponse? _parsedMeta;
  List<VoiceParsedItem> _editableItems = [];
  String _paymentMode = 'cash';
  String? _customerId;

  @override
  void initState() {
    super.initState();
    _initSpeech();
  }

  Future<void> _initSpeech() async {
    try {
      final ok = await _speech.initialize();
      if (mounted) setState(() => _speechReady = ok);
    } catch (_) {
      if (mounted) setState(() => _speechReady = false);
    }
  }

  @override
  void dispose() {
    _speech.stop();
    _utteranceCtrl.dispose();
    super.dispose();
  }

  Future<void> _toggleListen() async {
    if (!_speechReady) {
      setState(() => _error = 'Mic unavailable on this device. Type Hinglish order below to parse.');
      return;
    }
    if (_listening) {
      await _speech.stop();
      if (mounted) setState(() => _listening = false);
      return;
    }
    setState(() {
      _listening = true;
      _error = null;
    });
    await _speech.listen(
      listenOptions: SpeechListenOptions(localeId: _localeId),
      onResult: (result) {
        if (!mounted) return;
        setState(() => _utteranceCtrl.text = result.recognizedWords);
        if (result.finalResult) {
          setState(() => _listening = false);
          _parseUtterance();
        }
      },
    );
  }

  Future<void> _parseUtterance() async {
    final text = _utteranceCtrl.text.trim();
    if (text.isEmpty) return;
    setState(() {
      _parsing = true;
      _error = null;
      _successMsg = null;
    });
    try {
      final res = await ref.read(kiranaRepositoryProvider).parseVoice(text);
      if (!mounted) return;
      setState(() {
        _parsedMeta = res;
        _editableItems = [...res.items];
        _paymentMode = res.paymentMode;
        _customerId = res.customerId;
        _parsing = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _parsing = false;
        _error = e.toString();
      });
    }
  }

  Future<void> _oneTapCheckout() async {
    if (_editableItems.isEmpty) return;
    setState(() {
      _checkingOut = true;
      _error = null;
      _successMsg = null;
    });
    try {
      final repo = ref.read(kiranaRepositoryProvider);
      final cartLines = _editableItems
          .map((e) => CartLineItem(sku: e.sku, name: e.name, unitPrice: e.unitPrice, qty: e.qty))
          .toList();
      final res = await repo.checkoutCart(
        items: cartLines,
        paymentMode: _paymentMode,
        customerId: _paymentMode == 'udhaar' ? _customerId : null,
      );
      ref.invalidate(dashboardSummaryProvider);
      ref.invalidate(productsProvider);
      ref.invalidate(customersProvider);
      ref.invalidate(inventoryVelocityProvider);
      ref.invalidate(scoreProvider);

      if (!mounted) return;
      setState(() {
        _checkingOut = false;
        _successMsg = 'Sale confirmed (#${res.id}): ₹${res.total.toStringAsFixed(0)} via ${res.paymentMode.toUpperCase()}';
        _editableItems = [];
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _checkingOut = false;
        _error = e.toString();
      });
    }
  }

  double get _editableTotal => _editableItems.fold(0.0, (s, e) => s + e.lineTotal);

  @override
  Widget build(BuildContext context) {
    final currency = NumberFormat.currency(locale: 'en_IN', symbol: '₹', decimalDigits: 0);
    final customersAsync = ref.watch(customersProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Voice Billing (Hinglish)')),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(AppSpacing.md, AppSpacing.sm, AppSpacing.md, AppSpacing.xxl),
          children: [
            Row(
              children: [
                ChoiceChip(
                  label: const Text('Hindi (hi-IN)'),
                  selected: _localeId == 'hi_IN',
                  onSelected: (_) => setState(() => _localeId = 'hi_IN'),
                ),
                const SizedBox(width: AppSpacing.sm),
                ChoiceChip(
                  label: const Text('English (en-IN)'),
                  selected: _localeId == 'en_IN',
                  onSelected: (_) => setState(() => _localeId = 'en_IN'),
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.md),

            Center(
              child: GestureDetector(
                onTap: _toggleListen,
                child: Container(
                  width: 96,
                  height: 96,
                  decoration: BoxDecoration(
                    color: _listening ? AppColors.accent : AppColors.primary,
                    shape: BoxShape.circle,
                  ),
                  child: Icon(
                    _listening ? Icons.graphic_eq_rounded : Icons.mic_rounded,
                    size: 44,
                    color: _listening ? AppColors.primaryDark : Colors.white,
                  ),
                ),
              ),
            ),
            const SizedBox(height: AppSpacing.sm),
            Text(
              _listening ? 'Sun rahe hain... tap to stop' : 'Tap mic or type Hinglish order below',
              textAlign: TextAlign.center,
              style: AppText.bodyMuted,
            ),
            const SizedBox(height: AppSpacing.md),

            TextField(
              controller: _utteranceCtrl,
              maxLines: 2,
              decoration: const InputDecoration(
                labelText: 'Order bolen / likhen',
                hintText: 'e.g. "2 parle g, 1 maggi, sharma ji ke khate me"',
              ),
            ),
            const SizedBox(height: AppSpacing.sm),
            SizedBox(
              width: double.infinity,
              child: ElevatedButton.icon(
                style: ElevatedButton.styleFrom(minimumSize: const Size.fromHeight(48)),
                onPressed: _parsing ? null : _parseUtterance,
                icon: const Icon(Icons.auto_fix_high),
                label: Text(_parsing ? 'Parsing cascade...' : 'Parse Order'),
              ),
            ),

            if (_error != null) ...[
              const SizedBox(height: AppSpacing.md),
              Container(
                padding: const EdgeInsets.all(AppSpacing.md),
                decoration: BoxDecoration(color: AppColors.dangerSoft, borderRadius: BorderRadius.circular(AppRadius.md)),
                child: Text(_error!, style: AppText.body.copyWith(color: AppColors.danger)),
              ),
            ],
            if (_successMsg != null) ...[
              const SizedBox(height: AppSpacing.md),
              Container(
                padding: const EdgeInsets.all(AppSpacing.md),
                decoration: BoxDecoration(color: AppColors.successSoft, borderRadius: BorderRadius.circular(AppRadius.md)),
                child: Text(_successMsg!, style: AppText.h2.copyWith(color: AppColors.primary)),
              ),
            ],

            if (_parsedMeta != null) ...[
              const SizedBox(height: AppSpacing.lg),
              Row(
                children: [
                  StatusPill(
                    text: '${_parsedMeta!.tierUsed.toUpperCase()} (${(_parsedMeta!.confidence * 100).toStringAsFixed(0)}%)',
                    background: _parsedMeta!.fallbackUsed ? AppColors.accentSoft : AppColors.primarySoft,
                    foreground: AppColors.primaryDark,
                  ),
                  const SizedBox(width: AppSpacing.sm),
                  Text('${_parsedMeta!.latencyMs.toStringAsFixed(0)} ms', style: AppText.label),
                ],
              ),
              if (_parsedMeta!.unresolvedFragments.isNotEmpty) ...[
                const SizedBox(height: AppSpacing.sm),
                Text(
                  'Unresolved: ${_parsedMeta!.unresolvedFragments.join(", ")}',
                  style: AppText.body.copyWith(color: AppColors.danger, fontSize: 13),
                ),
              ],
              const SizedBox(height: AppSpacing.md),
              const SectionHeader(title: 'Confirm & edit items'),
              const SizedBox(height: AppSpacing.sm),
              if (_editableItems.isEmpty)
                Text('No items left in parsed cart.', style: AppText.bodyMuted)
              else
                ..._editableItems.asMap().entries.map((entry) {
                  final i = entry.key;
                  final item = entry.value;
                  return Container(
                    margin: const EdgeInsets.only(bottom: AppSpacing.sm),
                    padding: const EdgeInsets.all(AppSpacing.sm),
                    decoration: BoxDecoration(
                      color: AppColors.surface,
                      borderRadius: BorderRadius.circular(AppRadius.md),
                      border: Border.all(color: AppColors.border),
                    ),
                    child: Row(
                      children: [
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(item.name, style: AppText.body.copyWith(fontWeight: FontWeight.w700)),
                              Text(
                                '${currency.format(item.unitPrice)} x ${item.qty} = ${currency.format(item.lineTotal)}',
                                style: AppText.bodyMuted.copyWith(fontSize: 12.5),
                              ),
                            ],
                          ),
                        ),
                        IconButton(
                          tooltip: 'Decrease qty',
                          onPressed: () {
                            setState(() {
                              if (item.qty <= 1) {
                                _editableItems.removeAt(i);
                              } else {
                                _editableItems[i] = item.copyWith(qty: item.qty - 1);
                              }
                            });
                          },
                          icon: const Icon(Icons.remove_circle_outline),
                        ),
                        Text('${item.qty}', style: AppText.h2),
                        IconButton(
                          tooltip: 'Increase qty',
                          onPressed: () {
                            setState(() => _editableItems[i] = item.copyWith(qty: item.qty + 1));
                          },
                          icon: const Icon(Icons.add_circle_outline, color: AppColors.primary),
                        ),
                      ],
                    ),
                  );
                }),
              const SizedBox(height: AppSpacing.sm),
              SegmentedButton<String>(
                segments: const [
                  ButtonSegment(value: 'cash', label: Text('Cash')),
                  ButtonSegment(value: 'upi', label: Text('UPI')),
                  ButtonSegment(value: 'udhaar', label: Text('Udhaar')),
                ],
                selected: {_paymentMode},
                onSelectionChanged: (s) => setState(() => _paymentMode = s.first),
              ),
              if (_paymentMode == 'udhaar') ...[
                const SizedBox(height: AppSpacing.sm),
                customersAsync.when(
                  loading: () => const LinearProgressIndicator(),
                  error: (e, _) => Text('Could not load customers: $e'),
                  data: (custs) => DropdownButtonFormField<String>(
                    key: ValueKey(_customerId),
                    initialValue: custs.any((c) => c.id == _customerId) ? _customerId : null,
                    decoration: const InputDecoration(labelText: 'Customer khata'),
                    items: custs
                        .map((c) => DropdownMenuItem(value: c.id, child: Text('${c.name} (${currency.format(c.balance)})')))
                        .toList(),
                    onChanged: (v) => setState(() => _customerId = v),
                  ),
                ),
              ],
              const SizedBox(height: AppSpacing.md),
              SizedBox(
                width: double.infinity,
                child: ElevatedButton(
                  style: ElevatedButton.styleFrom(minimumSize: const Size.fromHeight(52)),
                  onPressed: _checkingOut || _editableItems.isEmpty ? null : _oneTapCheckout,
                  child: Text(
                    _checkingOut ? 'Saving...' : 'One-Tap Checkout · ${currency.format(_editableTotal)}',
                  ),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
