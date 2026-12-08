import assert from 'node:assert/strict';
import test from 'node:test';
import { appendAnalysis, readTradeStream } from './tradeStream.js';

function streamFromParts(parts) {
  const encoder = new TextEncoder();
  return new ReadableStream({
    start(controller) {
      for (const part of parts) controller.enqueue(encoder.encode(part));
      controller.close();
    },
  });
}

test('renders deltas even when network chunks split an event', async () => {
  const chunks = [];
  await readTradeStream(streamFromParts([
    '{"type":"delta","content":"Hello"}\n{"type":"del',
    'ta","content":" world"}\n{"type":"done"}\n',
  ]), (chunk) => chunks.push(chunk));
  assert.deepEqual(chunks, ['Hello', ' world']);
});

test('reports an error after preserving earlier deltas', async () => {
  const chunks = [];
  await assert.rejects(
    readTradeStream(streamFromParts([
      '{"type":"delta","content":"Partial"}\n',
      '{"type":"error","message":"Ollama disconnected"}\n',
    ]), (chunk) => chunks.push(chunk)),
    /Ollama disconnected/,
  );
  assert.deepEqual(chunks, ['Partial']);
});

test('rejects a stream that ends without a completion event', async () => {
  await assert.rejects(
    readTradeStream(streamFromParts(['{"type":"delta","content":"Partial"}\n']), () => {}),
    /ended before the trade analysis completed/,
  );
});

test('appendAnalysis adds streamed text to the current verdict', () => {
  assert.deepEqual(
    appendAnalysis({ status: 'Streaming', analysis: 'Hello' }, ' world'),
    { status: 'Streaming', analysis: 'Hello world' },
  );
});

test('appendAnalysis ignores text that arrives after the verdict was cleared', () => {
  assert.equal(appendAnalysis(null, 'late text'), null);
});

test('delivers sources before deltas and keeps them as text arrives', async () => {
  const source = { id: 'S1', documentId: 'player:1', title: 'Player', source: 'SQLite', url: 'https://example.com', text: 'Cap hit unknown' };
  const evidence = { type: 'sources', sources: [source], indexedAt: '2026-12-07' };
  const received = [];
  await readTradeStream(streamFromParts([
    JSON.stringify(evidence) + '\n',
    '{"type":"delta","content":"Answer [S1]"}\n{"type":"done"}\n',
  ]), content => received.push(content), event => received.push(event));
  assert.deepEqual(received, [evidence, 'Answer [S1]']);
  const previous = { status: 'Streaming', analysis: '', sources: [source], indexedAt: evidence.indexedAt };
  assert.deepEqual(appendAnalysis(previous, 'Answer'), { ...previous, analysis: 'Answer' });
});

test('rejects malformed evidence', async () => {
  await assert.rejects(readTradeStream(streamFromParts([
    '{"type":"sources","sources":[null],"indexedAt":"today"}\n',
  ]), () => {}), /invalid response/);
});
