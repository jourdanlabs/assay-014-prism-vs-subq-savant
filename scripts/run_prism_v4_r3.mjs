#!/usr/bin/env node
/**
 * Run PRISM v4 R3 (commit 1e46cdf, local Ollama Gemma 4 26B + Qwen3.8-27B cage —
 * research arm, NOT the shipping PRISM v5 product) on Blind-100 v3.
 *
 * Reads ONLY corpus/blind-100-v3/passages.json (never gold.json).
 * Writes checkpointed JSONL receipts to runs/track_p_prism_v4_r3_1e46cdf_v3/raw_calls.jsonl
 * and arm metadata to runs/track_p_prism_v4_r3_1e46cdf_v3/run_meta.json.
 */
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const V4_DIR = process.env.PRISM_V4_DIR || '/tmp/prism-v4-1e46cdf';
const { verifyV4, makeV4OllamaExtractor, V4_EXTRACTOR_MODEL, V4_WITNESS_MODEL } =
  await import(pathToFileURL(path.join(V4_DIR, 'src/v4/index.js')).href);

const armId = 'track_p_prism_v4_r3_1e46cdf_v3';
const armDir = path.join(ROOT, 'runs', armId);
fs.mkdirSync(armDir, { recursive: true });
const rawPath = path.join(armDir, 'raw_calls.jsonl');
const metaPath = path.join(armDir, 'run_meta.json');

const passages = JSON.parse(fs.readFileSync(path.join(ROOT, 'corpus/blind-100-v3/passages.json'), 'utf8'));

// Resume support
const done = new Map();
if (fs.existsSync(rawPath)) {
  for (const line of fs.readFileSync(rawPath, 'utf8').split('\n')) {
    if (!line.trim()) continue;
    const row = JSON.parse(line);
    done.set(row.id, row);
  }
}

const extract = makeV4OllamaExtractor();
const bigJson = (obj) => JSON.stringify(obj, (_, v) => (typeof v === 'bigint' ? String(v) : v));

console.log(`[${armId}] total=${passages.length} already_done=${done.size} extractor=${V4_EXTRACTOR_MODEL} witness=${V4_WITNESS_MODEL}`);

let released = [...done.values()].filter((r) => r.status === 'ANSWER').length;

for (let i = 0; i < passages.length; i++) {
  const row = passages[i];
  if (done.has(row.id)) continue;

  const calledUtc = new Date().toISOString();
  const t0 = performance.now();
  let res;
  try {
    res = await verifyV4({
      X: row.passage,
      extract,
      maxSwaps: 2,
    });
  } catch (e) {
    res = { verdict: 'REFUSED', code: 'RUNTIME_ERROR', error: e.message };
  }
  const latencyMs = Math.round(performance.now() - t0);
  const finishedUtc = new Date().toISOString();

  const preVetoRat = typeof res?.rational === 'string'
    ? res.rational
    : (typeof res?.value === 'string'
      ? res.value
      : (res?.value && typeof res.value === 'object' && 'n' in res.value && 'd' in res.value
        ? `${res.value.n}/${res.value.d}`
        : null));

  const isReleased = res?.verdict === 'PASS' && typeof preVetoRat === 'string';
  if (isReleased) released++;

  const rec = {
    arm_id: armId,
    track: 'P',
    corpus: 'blind-100-v3',
    id: row.id,
    sample_idx: 0,
    called_utc: calledUtc,
    finished_utc: finishedUtc,
    latency_ms: latencyMs,
    commit: '1e46cdf',
    extractor_model: V4_EXTRACTOR_MODEL,
    witness_model: V4_WITNESS_MODEL,
    status: isReleased ? 'ANSWER' : 'REFUSE',
    rational: isReleased ? preVetoRat : null,
    pre_veto_rational: preVetoRat,
    verdict: res?.verdict ?? null,
    gate_code: res?.code ?? null,
    decision: res?.decision ?? null,
    witness_entailed: res?.witness?.entailed ?? null,
    witness_code: res?.witness?.code ?? null,
    witness_reason: res?.witness?.reason ?? null,
    request_passage: row.passage,
    raw_result: JSON.parse(bigJson({
      verdict: res?.verdict ?? null,
      code: res?.code ?? null,
      value: res?.value ?? null,
      rational: res?.rational ?? null,
      decision: res?.decision ?? null,
      witnessEntailed: res?.witness?.entailed ?? null,
      witnessCode: res?.witness?.code ?? null,
      witnessReason: res?.witness?.reason ?? null,
    })),
  };

  fs.appendFileSync(rawPath, bigJson(rec) + '\n', 'utf8');
  done.set(row.id, rec);

  console.log(
    `${row.id} | ${rec.status.padEnd(6)} | ${String(rec.rational ?? rec.gate_code ?? '').padEnd(24)} ` +
    `| preVeto=${String(rec.pre_veto_rational ?? '-').padEnd(12)} | ${latencyMs}ms | done=${done.size}/${passages.length} released=${released}`
  );
}

const allRecs = [...done.values()].sort((a, b) => a.id.localeCompare(b.id));
const latencies = allRecs.map((r) => r.latency_ms).sort((a, b) => a - b);
const mid = Math.floor(latencies.length / 2);
const medMs = latencies.length % 2 ? latencies[mid] : (latencies[mid - 1] + latencies[mid]) / 2;

const meta = {
  arm_id: armId,
  track: 'P',
  corpus: 'blind-100-v3',
  requested_model: 'prism-v4-r3@1e46cdf (research arm: local gemma4:26b + Qwen3.8-27B)',
  returned_models: [`prism-v4-r3@1e46cdf (${V4_EXTRACTOR_MODEL} + ${V4_WITNESS_MODEL})`],
  reasoning_effort: null,
  samples_per_passage: 1,
  workers: 1,
  first_call_utc: allRecs[0]?.called_utc ?? null,
  last_call_utc: allRecs[allRecs.length - 1]?.finished_utc ?? null,
  expected_calls: passages.length,
  completed_unique_pairs: allRecs.length,
  http_200_unique_pairs: allRecs.length,
  error_count: allRecs.filter((r) => r.gate_code === 'RUNTIME_ERROR').length,
  errors: allRecs.filter((r) => r.gate_code === 'RUNTIME_ERROR').map((r) => ({ id: r.id, code: r.gate_code })),
  median_latency_ms: medMs,
  total_spend_usd: 0.0,
  total_prompt_tokens: 0,
  total_cached_tokens: 0,
  total_completion_tokens: 0,
  total_reasoning_tokens: 0,
};
fs.writeFileSync(metaPath, JSON.stringify(meta, null, 2) + '\n', 'utf8');
console.log(`[${armId}] COMPLETE: ${allRecs.length}/${passages.length} released=${released} med_ms=${medMs}`);
