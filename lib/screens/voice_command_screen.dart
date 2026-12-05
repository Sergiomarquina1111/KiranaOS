import 'package:flutter/material.dart';
import 'package:qr_flutter/qr_flutter.dart';
import 'package:speech_to_text/speech_to_text.dart';

import '../services/api_service.dart';

/// Speak an English sentence such as "five Parle-G and two Rin sold".
/// The phone turns speech into text, the backend's local AI model plans the
/// action, and the shopkeeper confirms before anything is saved.
class VoiceCommandScreen extends StatefulWidget {
  const VoiceCommandScreen({super.key});

  @override
  State<VoiceCommandScreen> createState() => _VoiceCommandScreenState();
}

class _VoiceCommandScreenState extends State<VoiceCommandScreen> {
  final _speech = SpeechToText();
  final _api = ApiService();

  bool _ready = false;
  bool _listening = false;
  bool _busy = false;
  bool _isError = false;
  String _heard = '';
  String _reply = 'Tap the mic and say a sale, for example: five Parle-G and two Rin sold.';

  String? _planId;
  List<dynamic> _previewItems = [];
  String? _previewTotal;
  String? _upiUri;

  @override
  void initState() {
    super.initState();
    _initSpeech();
  }

  Future<void> _initSpeech() async {
    final ok = await _speech.initialize(
      onError: (e) => _showError('Voice error: ${e.errorMsg}'),
      onStatus: (status) {
        if (status == 'done' || status == 'notListening') {
          if (mounted) setState(() => _listening = false);
        }
      },
    );
    if (!mounted) return;
    setState(() => _ready = ok);
    if (!ok) {
      _showError('Microphone or speech recognition is not available on this phone.');
    }
  }

  void _showError(String message) {
    if (!mounted) return;
    setState(() {
      _reply = message;
      _isError = true;
      _listening = false;
    });
  }

  void _resetPreview() {
    _planId = null;
    _previewItems = [];
    _previewTotal = null;
    _upiUri = null;
  }

  Future<void> _toggleListen() async {
    if (_listening) {
      await _speech.stop();
      setState(() => _listening = false);
      return;
    }
    if (!_ready || _busy) return;

    setState(() {
      _listening = true;
      _heard = '';
      _isError = false;
      _resetPreview();
    });

    await _speech.listen(
      localeId: 'en_IN', // English (India). Only English in this version.
      listenFor: const Duration(seconds: 20),
      pauseFor: const Duration(seconds: 3),
      onResult: (result) {
        setState(() => _heard = result.recognizedWords);
        if (result.finalResult) {
          setState(() => _listening = false);
          _send(result.recognizedWords);
        }
      },
    );
  }

  Future<void> _send(String text) async {
    if (text.trim().isEmpty) {
      _showError('I did not hear anything. Tap the mic and try again.');
      return;
    }
    setState(() => _busy = true);
    try {
      final res = await _api.post('/agent/command', {'text': text});
      setState(() {
        _isError = false;
        _reply = (res['reply'] ?? '') as String;
        if (res['type'] == 'sale_preview') {
          _planId = res['plan_id'] as String?;
          _previewItems = (res['items'] as List<dynamic>?) ?? [];
          _previewTotal = res['total']?.toString();
        }
      });
    } on ApiException catch (e) {
      _showError(e.message);
    } catch (_) {
      _showError('Could not reach the server. Is the backend running?');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _confirm(String payment) async {
    final planId = _planId;
    if (planId == null) return;
    setState(() => _busy = true);
    try {
      final res = await _api.post('/agent/confirm', {'plan_id': planId, 'payment': payment});
      setState(() {
        _isError = false;
        _reply = (res['message'] ?? 'Sale saved.') as String;
        _upiUri = res['upi_uri'] as String?;
        _resetPreview();
      });
    } on ApiException catch (e) {
      _showError(e.message);
      setState(_resetPreview);
    } catch (_) {
      _showError('Could not reach the server. Sale not saved. Please try again.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  void dispose() {
    _speech.stop();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final hasPreview = _planId != null;

    return Scaffold(
      appBar: AppBar(title: const Text('Voice assistant')),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const SizedBox(height: 12),
            Center(
              child: GestureDetector(
                onTap: _busy ? null : _toggleListen,
                child: Container(
                  width: 110,
                  height: 110,
                  decoration: BoxDecoration(
                    color: _listening ? Colors.red.shade600 : theme.colorScheme.primary,
                    shape: BoxShape.circle,
                  ),
                  child: Icon(
                    _listening ? Icons.stop_rounded : Icons.mic_rounded,
                    size: 50,
                    color: Colors.white,
                  ),
                ),
              ),
            ),
            const SizedBox(height: 12),
            Center(
              child: Text(
                _listening ? 'Listening... tap to stop' : (_busy ? 'Thinking...' : 'Tap to speak'),
                style: theme.textTheme.titleMedium,
              ),
            ),
            if (_heard.isNotEmpty) ...[
              const SizedBox(height: 16),
              Text('You said: "$_heard"',
                  style: const TextStyle(fontStyle: FontStyle.italic)),
            ],
            const SizedBox(height: 16),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Text(
                  _reply,
                  style: TextStyle(
                    fontSize: 16,
                    color: _isError ? Colors.red.shade700 : null,
                  ),
                ),
              ),
            ),
            if (hasPreview) ...[
              const SizedBox(height: 16),
              Text('Please check before saving', style: theme.textTheme.titleSmall),
              const SizedBox(height: 8),
              ..._previewItems.map((raw) {
                final item = raw as Map<String, dynamic>;
                return ListTile(
                  dense: true,
                  contentPadding: EdgeInsets.zero,
                  title: Text(item['name'] as String),
                  trailing: Text('${item['quantity']} x ${item['price']}'),
                );
              }),
              const Divider(),
              Text('Total: Rs ${_previewTotal ?? '0'}',
                  style: theme.textTheme.titleLarge),
              const SizedBox(height: 12),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton(
                      onPressed: _busy ? null : () => _confirm('cash'),
                      child: const Text('Paid in cash'),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: FilledButton(
                      onPressed: _busy ? null : () => _confirm('upi'),
                      child: const Text('Show UPI QR'),
                    ),
                  ),
                ],
              ),
              TextButton(
                onPressed: _busy ? null : () => setState(_resetPreview),
                child: const Text('Cancel this sale'),
              ),
            ],
            if (_upiUri != null) ...[
              const SizedBox(height: 16),
              Center(
                child: Column(
                  children: [
                    QrImageView(data: _upiUri!, size: 220),
                    const SizedBox(height: 8),
                    const Text('Customer scans this with any UPI app.'),
                  ],
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
