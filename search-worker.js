// Meaning search, run off the main thread so the animations stay smooth.
// Messages in:  {type:'init', docs:[{id, text}]}   {type:'query', qid, text}
// Messages out: {type:'progress', loaded, total}   {type:'ready'}   {type:'result', qid, sims:{id:score}}   {type:'error', message}
import { pipeline, env } from './vendor/transformers.min.js';

const base = new URL('./', import.meta.url).href;
env.allowRemoteModels = false;          // everything is served with the site
env.allowLocalModels = true;
env.localModelPath = './model/';
env.useBrowserCache = true;             // the browser keeps the model after the first visit
env.backends.onnx.wasm.numThreads = 1;
env.backends.onnx.wasm.wasmPaths = { mjs: base + 'vendor/ort-wasm-simd-threaded.mjs', wasm: base + 'vendor/ort-wasm-simd-threaded.wasm' };

const MODEL = 'Xenova/bge-small-en-v1.5';
// BGE works best when the question carries this instruction and verses don't
const ASK = 'Represent this sentence for searching relevant passages: ';
const OPTS = { pooling: 'cls', normalize: true };
let embed = null, ids = [], vecs = [];
const files = {};

async function init(docs) {
  embed = await pipeline('feature-extraction', MODEL, {
    dtype: 'q8', device: 'wasm',
    progress_callback: p => {
      if (p.status === 'progress' && p.file) {
        files[p.file] = [p.loaded || 0, p.total || 0];
        let loaded = 0, total = 0;
        for (const [l, t] of Object.values(files)) { loaded += l; total += t; }
        postMessage({ type: 'progress', loaded, total });
      }
    }
  });
  ids = docs.map(d => d.id);
  const out = await embed(docs.map(d => d.text), OPTS);
  vecs = out.tolist();
  postMessage({ type: 'ready' });
}

async function query(qid, text) {
  const q = (await embed(ASK + text, OPTS)).tolist()[0];
  const sims = {};
  vecs.forEach((v, i) => { let s = 0; for (let k = 0; k < v.length; k++) s += v[k] * q[k]; sims[ids[i]] = s; });
  postMessage({ type: 'result', qid, sims });
}

onmessage = e => {
  const m = e.data;
  const run = m.type === 'init' ? init(m.docs) : m.type === 'query' ? query(m.qid, m.text) : null;
  if (run) run.catch(err => postMessage({ type: 'error', qid: m.qid, message: String(err && err.message || err) }));
};
