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
const LIMITS = { messages: 20, chars: 9000, total: 30000, perMinute: 8, perDay: 80 };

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
      const out = await env.AI.run(env.MODEL || DEFAULT_MODEL, {
        messages: msgs.map(m => ({ role: m.role, content: m.content })),
        max_tokens: 700,
        temperature: 0.7,
        chat_template_kwargs: { enable_thinking: false },   // a quick, conversational answer
      });
      const text = (out && (out.response ?? (out.choices && out.choices[0] && out.choices[0].message && out.choices[0].message.content))) || '';
      return reply({ text: String(text).trim() });
    } catch (e) {
      const msg = String(e && e.message || e);
      if (/neuron|quota|limit|429|capacity/i.test(msg)) return reply({ error: 'quota' }, 429);
      console.error(msg);
      return reply({ error: 'The model did not answer.' }, 502);
    }
  },
};
