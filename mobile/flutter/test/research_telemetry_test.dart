import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:wvab_mobile/core/telemetry/research_telemetry.dart';

void main() {
  test('disabled telemetry emits no record or resource sample', () {
    final rows = <String>[];
    final telemetry = ResearchTelemetry(
      enabled: false, sink: rows.add, readRss: () => throw StateError('unexpected'),
    );
    expect(telemetry.begin('test'), isNull);
    expect(rows, isEmpty);
  });

  test('opt-in span emits a single structured monotonic record', () {
    final rows = <String>[];
    final telemetry = ResearchTelemetry(
      enabled: true, sink: rows.add, readRss: () => 12345,
    );
    final span = telemetry.begin('onnx_tensor_to_detections')!;
    span.finish(success: true);
    span.finish(success: false);
    final row = jsonDecode(rows.single.substring(ResearchTelemetry.prefix.length)) as Map<String, dynamic>;
    expect(row['schema'], 1);
    expect(row['success'], true);
    expect(row['rss_bytes'], 12345);
    expect(row['duration_us'], greaterThanOrEqualTo(0));
    expect(row['duration_us'], row['end_us'] - row['start_us']);
    expect(row.containsKey('text'), false);
  });

  test('unavailable RSS and sink failure do not disrupt app', () {
    final rows = <String>[];
    final telemetry = ResearchTelemetry(
      enabled: true, sink: rows.add, readRss: () => throw UnsupportedError('unsupported'),
    );
    telemetry.begin('tts_plugin_call')!.finish(success: false);
    final row = jsonDecode(rows.single.substring(ResearchTelemetry.prefix.length)) as Map<String, dynamic>;
    expect(row['rss_bytes'], isNull);
    expect(row['success'], false);
    final failing = ResearchTelemetry(enabled: true, sink: (_) => throw StateError('sink'));
    expect(() => failing.begin('test')!.finish(success: true), returnsNormally);
  });
}
