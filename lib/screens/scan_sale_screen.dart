import 'package:flutter/material.dart';
import 'package:mobile_scanner/mobile_scanner.dart';

import '../services/api_service.dart';
import '../services/auth_service.dart';
import 'voice_command_screen.dart';

/// Scan a product barcode to record one sale. Stock goes down on the server.
class ScanSaleScreen extends StatefulWidget {
  const ScanSaleScreen({super.key});

  @override
  State<ScanSaleScreen> createState() => _ScanSaleScreenState();
}

class _ScanSaleScreenState extends State<ScanSaleScreen> {
  final _scanner = MobileScannerController();
  final _api = ApiService();
  final _auth = AuthService();

  int _qty = 1;
  bool _busy = false;
  bool _paused = false; // stops after one scan, so one barcode is not sold twice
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
      final res = await _api.recordSale(barcode: code, qty: _qty);
      await _scanner.stop();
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
        _message = 'Could not reach the server. Is the backend running?';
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
        title: const Text('Sell item'),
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
          Expanded(
            child: ClipRRect(
              child: MobileScanner(controller: _scanner, onDetect: _onDetect),
            ),
          ),
          Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    IconButton(
                      onPressed: _qty > 1 ? () => setState(() => _qty--) : null,
                      icon: const Icon(Icons.remove_circle_outline),
                    ),
                    Text('Quantity: $_qty', style: Theme.of(context).textTheme.titleMedium),
                    IconButton(
                      onPressed: () => setState(() => _qty++),
                      icon: const Icon(Icons.add_circle_outline),
                    ),
                  ],
                ),
                const SizedBox(height: 8),
                Text(_message, textAlign: TextAlign.center, style: TextStyle(color: _messageColor)),
                if (_paused) ...[
                  const SizedBox(height: 12),
                  FilledButton(onPressed: _scanNext, child: const Text('Scan next item')),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }
}
