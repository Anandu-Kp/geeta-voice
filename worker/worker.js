/**
 * Ask the Gita: a small Cloudflare Worker that lets the GitHub Pages site talk to a free open model
 * through Cloudflare Workers AI. No API key is involved: the model runs on your own Cloudflare account,
 * through the "AI" binding.
 *
 * Setup (see worker/README.md): create a Worker, paste this file, add a Workers AI binding named AI,
 * and set ALLOWED_ORIGIN to your site, e.g. https://anandu-kp.github.io
 *
 * On the Workers Free plan, Workers AI has a daily free allowance. When it is used up, requests fail
 * until the next day (UTC) instead of costing money; the page then falls back to verse mode.
 */
const DEFAULT_MODEL = '@cf/google/gemma-4-26b-a4b-it';
// Tried in order if the first model fails (for example if Cloudflare renames or retires it).
const FALLBACK_MODELS = ['@cf/google/gemma-3-12b-it', '@cf/meta/llama-3.3-70b-instruct-fp8-fast'];

function textOf(out) {
  if (!out) return '';
  if (typeof out.response === 'string') return out.response;
  const c = out.choices && out.choices[0];
  return (c && c.message && (c.message.content || '')) || (c && c.text) || '';
}
// Ask one model; first with thinking switched off, then plainly if the model rejects that option.
async function ask(env, model, messages) {
  const base = { messages, max_tokens: 700, temperature: 0.7 };
  try {
    const t = textOf(await env.AI.run(model, { ...base, chat_template_kwargs: { enable_thinking: false } }));
    if (t.trim()) return t;
  } catch (e) { if (/neuron|quota|allocation|daily/i.test(String(e && e.message || e))) throw e; }
  return textOf(await env.AI.run(model, base));
}
async function answer(env, messages) {
  const models = [env.MODEL || DEFAULT_MODEL, ...FALLBACK_MODELS.filter(m => m !== (env.MODEL || DEFAULT_MODEL))];
  let last;
  for (const model of models) {
    try { const t = (await ask(env, model, messages)).trim(); if (t) return { text: t, model }; last = new Error(model + ' returned an empty answer'); }
    catch (e) { last = e; if (/neuron|quota|allocation|daily/i.test(String(e && e.message || e))) throw e; console.error(model, String(e && e.message || e)); }
  }
  throw last || new Error('No model answered');
}
const LIMITS = { messages: 20, chars: 16000, total: 48000, perMinute: 8, perDay: 80 };

// Best-effort limit per visitor (per Worker instance; resets when Cloudflare recycles the instance).
const seen = new Map();
function allow(ip) {
  const now = Date.now(), day = 864e5;
  const list = (seen.get(ip) || []).filter(t => now - t < day);
  if (list.filter(t => now - t < 6e4).length >= LIMITS.perMinute || list.length >= LIMITS.perDay) { seen.set(ip, list); return false; }
  list.push(now); seen.set(ip, list);
  if (seen.size > 5000) seen.clear();
  return true;
}

export default {
  async fetch(request, env) {
    const origin = request.headers.get('Origin') || '';
    const allowed = String(env.ALLOWED_ORIGIN || '').split(',').map(s => s.trim().replace(/\/$/, '')).filter(Boolean);
    const okOrigin = allowed.length === 0 || allowed.includes(origin);
    const cors = { 'Access-Control-Allow-Origin': okOrigin && origin ? origin : allowed[0] || '*', 'Access-Control-Allow-Methods': 'POST, OPTIONS', 'Access-Control-Allow-Headers': 'Content-Type', 'Vary': 'Origin' };
    const reply = (obj, status = 200) => new Response(JSON.stringify(obj), { status, headers: { ...cors, 'Content-Type': 'application/json; charset=utf-8' } });

    if (request.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors });
    // Open the Worker's address in a browser to check its setup; add ?test=1 to also ask the model one question.
    if (request.method === 'GET') {
      const info = { worker: 'ask-the-gita', ai_binding: !!env.AI, allowed_origin: allowed.join(', ') || '(any)', model: env.MODEL || DEFAULT_MODEL };
      if (new URL(request.url).searchParams.has('test') && env.AI) {
        if (!allow(request.headers.get('CF-Connecting-IP') || 'unknown')) return reply({ ...info, test: 'rate_limited' }, 429);
        try { const r = await answer(env, [{ role: 'user', content: 'In one short sentence, say namaste and introduce yourself.' }]); info.test = 'ok'; info.answered_by = r.model; info.reply = r.text; }
        catch (e) { info.test = 'failed'; info.error = String(e && e.message || e); }
      }
      return reply(info);
    }
    if (request.method !== 'POST') return reply({ error: 'Send a POST request.' }, 405);
    if (!okOrigin) return reply({ error: 'This site is not allowed to use this Worker.' }, 403);
    if (!env.AI) return reply({ error: 'The Workers AI binding named AI is missing.' }, 500);
    if (!allow(request.headers.get('CF-Connecting-IP') || 'unknown')) return reply({ error: 'rate_limited' }, 429);

    let body;
    try { body = await request.json(); } catch { return reply({ error: 'Invalid JSON.' }, 400); }
    const msgs = Array.isArray(body && body.messages) ? body.messages.slice(-LIMITS.messages) : [];
    let total = 0;
    for (const m of msgs) {
      if (!m || (m.role !== 'user' && m.role !== 'assistant') || typeof m.content !== 'string' || m.content.length > LIMITS.chars) return reply({ error: 'Invalid messages.' }, 400);
      total += m.content.length;
    }
    if (!msgs.length || msgs[msgs.length - 1].role !== 'user' || total > LIMITS.total) return reply({ error: 'Invalid messages.' }, 400);

    try {
      const r = await answer(env, msgs.map(m => ({ role: m.role, content: m.content })));
      return reply({ text: r.text, model: r.model });
    } catch (e) {
      const msg = String(e && e.message || e);
      if (/neuron|quota|allocation|daily/i.test(msg)) return reply({ error: 'quota' }, 429);
      return reply({ error: 'The model did not answer: ' + msg.slice(0, 300) }, 502);
    }
  },
};
