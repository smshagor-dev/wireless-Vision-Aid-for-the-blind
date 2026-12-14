import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart';

/// Explicitly enabled for a research build. No images, labels, spoken text,
/// credentials, or identifiers from the camera stream are emitted.
class ResearchTelemetry {
  ResearchTelemetry({
    this.enabled = const bool.fromEnvironment('WVAB_RESEARCH_TELEMETRY'),
    void Function(String)? sink,
    int Function()? readRss,
  }) : _sink = sink ?? debugPrintSynchronously,
       _readRss = readRss ?? _currentRss;

  static final instance = ResearchTelemetry();
  static const prefix = 'WVAB_RESEARCH ';
  final bool enabled;
  final void Function(String) _sink;
  final int Function() _readRss;
  final Stopwatch _clock = Stopwatch()..start();
  int _sequence = 0;

  static int _currentRss() => ProcessInfo.currentRss;

  ResearchSpan? begin(String stage) {
    if (!enabled) return null;
    return ResearchSpan._(this, stage, ++_sequence, _clock.elapsedMicroseconds);
  }

  void _finish(ResearchSpan span, bool success) {
    final endUs = _clock.elapsedMicroseconds;
    int? rssBytes;
    try {
      final rss = _readRss();
      if (rss > 0) rssBytes = rss;
    } catch (_) {
      // Unsupported platform: leave missing, not zero.
    }
    try {
      _sink('$prefix${jsonEncode(<String, Object?>{
        'schema': 1,
        'sequence': span.sequence,
        'stage': span.stage,
        'start_us': span.startUs,
        'end_us': endUs,
        'duration_us': endUs - span.startUs,
        'success': success,
        'rss_bytes': rssBytes,
      })}');
    } catch (_) {
      // Observability must not change inference or speech behavior.
    }
  }
}

class ResearchSpan {
  ResearchSpan._(this._owner, this.stage, this.sequence, this.startUs);

  final ResearchTelemetry _owner;
  final String stage;
  final int sequence;
  final int startUs;
  bool _finished = false;

  void finish({required bool success}) {
    if (_finished) return;
    _finished = true;
    _owner._finish(this, success);
  }
}
