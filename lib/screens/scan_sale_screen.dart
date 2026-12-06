import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:mobile_scanner/mobile_scanner.dart';

import '../services/api_client.dart';
import '../services/auth_service.dart';
import 'voice_command_screen.dart';

class ScanSaleScreen extends ConsumerStatefulWidget {
  const ScanSaleScreen({super.key});

  @override
  ConsumerState<ScanSaleScreen> createState() => _ScanSaleScreenState();
}

class _ScanSaleScreenState extends ConsumerState<ScanSaleScreen> {
  final _scanner = MobileScannerController();
  final _auth = AuthService();

  int _qty = 1;
  bool _busy = false;
  bool _paused = false;
  String _message = 'Point the camera at a product barcode';
  Color _messageColor = Colors.black54;

  @override
  void dispose() {
    _scanner.dispose();
    super.dispose();
  }

  Future<void> _onDetect(BarcodeCapture capture) async {
    if (_busy || _paused || capture.barcodes.isEmpty) return;
    final code = capture.barcodes.first.rawValue;
    if (code == null) return;

    setState(() => _busy = true);
    try {
      final res = await ref.read(apiClientProvider).post('/sales/scan', {
        'barcode': code,
        'qty': _qty,
        'payment': 'cash',
      }) as Map<String, dynamic>;
      await _scanner.stop();
      ref.invalidate(dashboardSummaryProvider);
      ref.invalidate(productsProvider);
      setState(() {
        _paused = true;
        _message = '${res['product']} x${res['qty']} sold. Stock left: ${res['stock_left']}';
        _messageColor = Colors.green.shade700;
      });
    } on ApiException catch (e) {
      setState(() {
        _message = e.message;
        _messageColor = Colors.red.shade700;
      });
    } catch (_) {
      setState(() {
        _message = 'Could not reach the server.';
        _messageColor = Colors.red.shade700;
      });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _scanNext() async {
    await _scanner.start();
    setState(() {
      _paused = false;
      _qty = 1;
      _message = 'Point the camera at a product barcode';
      _messageColor = Colors.black54;
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Scan & Sell'),
        actions: [
          IconButton(
            tooltip: 'Voice assistant',
            icon: const Icon(Icons.mic),
            onPressed: () => Navigator.of(context).push(
              MaterialPageRoute(builder: (_) => const VoiceCommandScreen()),
            ),
          ),
          IconButton(
            tooltip: 'Sign out',
            icon: const Icon(Icons.logout),
            onPressed: () => _auth.signOut(),
          ),
        ],
      ),
      body: Column(
        children: [
          Expanded(child: MobileScanner(controller: _scanner, onDetect: _onDetect)),
          Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              children: [
                Text(_message, style: TextStyle(color: _messageColor, fontWeight: FontWeight.w600)),
                const SizedBox(height: 12),
                Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    IconButton(
                      onPressed: _qty > 1 ? () => setState(() => _qty--) : null,
                      icon: const Icon(Icons.remove_circle_outline),
                    ),
                    Text('Qty: $_qty'),
                    IconButton(
                      onPressed: () => setState(() => _qty++),
                      icon: const Icon(Icons.add_circle_outline),
                    ),
                    const SizedBox(width: 16),
                    if (_paused)
                      ElevatedButton(onPressed: _scanNext, child: const Text('Scan Next')),
                  ],
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
