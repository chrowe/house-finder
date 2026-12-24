// House finder notes API (#111): a Cloudflare Pages Function in front of a
// D1 database, served from the same origin as index.html so the browser
// needs no CORS and the API deploys with every push, preview branches
// included. One catch-all route file on purpose: Pages turns every .js file
// under functions/ into a route, so shared helpers would otherwise need a
// separate import path.
//
// Bindings (set in the Pages dashboard, see README "Notes database"):
//   DB           D1 database (house-finder)
//   OWNER_TOKEN  secret: Chris's key, entered once per browser in the app
//   AGENT_TOKEN  secret: for Claude and other scripts; can only write
//                Claude's take, never my_notes
//
// Reads are open (same as the old Firestore setup); every write needs
// `Authorization: Bearer <token>`. Request/response formats are documented
// in AGENTS.md ("Notes database API").

const STATUSES = new Set(['', 'interested', 'maybe', 'rejected', 'visited']);
const CLASSES = new Set(['fit', 'maybe', 'no']);
const SPAN_RE = /^[A-Za-z0-9-]{1,40}$/;
const MAX_NOTES = 10000;
const MAX_REASON = 2000;
const MAX_SOURCE = 200;
const MAX_BULK = 5000; // Montpelier has ~3,020 parcels

const json = (body, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' },
  });
const fail = (status, error) => json({ error }, status);
class HttpError extends Error {
  constructor(status, message) { super(message); this.status = status; }
}
const bad = msg => { throw new HttpError(400, msg); };

// Constant-time comparison so a token can't be guessed byte by byte from timing.
function sameToken(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string' || !a || !b) return false;
  const enc = new TextEncoder();
  const x = enc.encode(a), y = enc.encode(b);
  let diff = x.length ^ y.length;
  for (let i = 0; i < Math.max(x.length, y.length); i++) diff |= (x[i] ?? 0) ^ (y[i] ?? 0);
  return diff === 0;
}
function roleOf(request, env) {
  const m = /^Bearer\s+(.+)$/i.exec(request.headers.get('authorization') || '');
  if (!m) return null;
  const token = m[1].trim();
  if (sameToken(token, env.OWNER_TOKEN)) return 'owner';
  if (sameToken(token, env.AGENT_TOKEN)) return 'agent';
  return null;
}
function requireRole(role, allowed) {
  if (!role) throw new HttpError(401, 'Missing or wrong key (Authorization: Bearer <token>).');
  if (!allowed.includes(role)) throw new HttpError(403, 'This key can\'t write here.');
}

async function body(request) {
  try { return await request.json(); } catch { bad('Body must be JSON.'); }
}
function checkSpan(span) {
  if (typeof span !== 'string' || !SPAN_RE.test(span)) bad(`Bad span: ${JSON.stringify(span)}`);
  return span;
}
function str(v, max, name) {
  if (v == null) return '';
  if (typeof v !== 'string') bad(`${name} must be a string.`);
  if (v.length > max) bad(`${name} is longer than ${max} characters.`);
  return v;
}
function isoOrNow(v) {
  if (v == null || v === '') return new Date().toISOString();
  const t = Date.parse(v);
  if (Number.isNaN(t)) bad(`Bad updatedAt: ${JSON.stringify(v)}`);
  return new Date(t).toISOString();
}
function cleanTake(item) {
  if (!item || typeof item !== 'object') bad('Each item must be an object.');
  const cls = String(item.class ?? '').trim().toLowerCase();
  if (!CLASSES.has(cls)) bad(`class must be Fit, Maybe or No (span ${item.span}).`);
  return {
    span: checkSpan(item.span),
    class: cls,
    reason: str(item.reason, MAX_REASON, 'reason'),
    source: str(item.source, MAX_SOURCE, 'source'),
  };
}

// --- handlers ---------------------------------------------------------------

async function getAll(env) {
  const [mine, claude] = await env.DB.batch([
    env.DB.prepare('SELECT span, status, notes, updated_at FROM my_notes'),
    env.DB.prepare('SELECT span, class, reason, source, updated_at FROM claude_takes'),
  ]);
  const out = { mine: {}, claude: {} };
  for (const r of mine.results) out.mine[r.span] = { status: r.status, notes: r.notes, updatedAt: r.updated_at };
  for (const r of claude.results) out.claude[r.span] = { class: r.class, reason: r.reason, source: r.source, updatedAt: r.updated_at };
  return json(out);
}

// PUT /api/notes/:span  {status?, notes?}  - a patch: omitted fields keep
// their stored value. A row whose status and notes both end up empty is
// deleted, so "cleared" and "never set" look the same.
async function putMine(env, span, b) {
  const status = b.status === undefined ? null : str(b.status, 20, 'status');
  if (status !== null && !STATUSES.has(status)) bad('status must be interested, maybe, rejected, visited or empty.');
  const notes = b.notes === undefined ? null : str(b.notes, MAX_NOTES, 'notes');
  const now = new Date().toISOString();
  const row = await env.DB.prepare(
    `INSERT INTO my_notes (span, status, notes, updated_at) VALUES (?1, coalesce(?2, ''), coalesce(?3, ''), ?4)
     ON CONFLICT(span) DO UPDATE SET
       status = coalesce(?2, my_notes.status),
       notes = coalesce(?3, my_notes.notes),
       updated_at = ?4
     RETURNING span, status, notes, updated_at`
  ).bind(span, status, notes, now).first();
  if (row.status === '' && row.notes === '') {
    await env.DB.prepare('DELETE FROM my_notes WHERE span = ?1').bind(span).run();
    return json({ span, deleted: true });
  }
  return json({ span, status: row.status, notes: row.notes, updatedAt: row.updated_at });
}

// POST /api/notes {items:[{span,status,notes,updatedAt}]} - owner only, for
// the one-time Firestore copy. Only fills spans that have no row yet, so it
// can never overwrite something already saved in D1, and is safe to rerun.
async function bulkMine(env, b) {
  const items = Array.isArray(b.items) ? b.items : bad('Body must be {"items": [...]}.');
  if (items.length > MAX_BULK) bad(`At most ${MAX_BULK} items per request.`);
  const rows = items.map(it => {
    const status = str(it.status, 20, 'status');
    if (!STATUSES.has(status)) bad(`Bad status for span ${it.span}.`);
    return { span: checkSpan(it.span), status, notes: str(it.notes, MAX_NOTES, 'notes'), updated_at: isoOrNow(it.updatedAt) };
  }).filter(r => r.status || r.notes);
  if (!rows.length) return json({ received: items.length, inserted: 0 });
  // One statement for the whole batch: D1's free plan allows only 50 queries
  // per invocation and 100 bound parameters per query, so the rows go in as
  // a single JSON parameter and are unpacked with json_each.
  const res = await env.DB.prepare(
    `INSERT INTO my_notes (span, status, notes, updated_at)
     SELECT json_extract(value, '$.span'), json_extract(value, '$.status'),
            json_extract(value, '$.notes'), json_extract(value, '$.updated_at')
     FROM json_each(?1) WHERE true
     ON CONFLICT(span) DO NOTHING`
  ).bind(JSON.stringify(rows)).run();
  return json({ received: items.length, inserted: res.meta.changes });
}

async function putTake(env, span, b) {
  const t = cleanTake({ ...b, span });
  const now = new Date().toISOString();
  await env.DB.prepare(
    `INSERT INTO claude_takes (span, class, reason, source, updated_at) VALUES (?1, ?2, ?3, ?4, ?5)
     ON CONFLICT(span) DO UPDATE SET class = ?2, reason = ?3, source = ?4, updated_at = ?5`
  ).bind(t.span, t.class, t.reason, t.source, now).run();
  return json({ ...t, updatedAt: now });
}

// POST /api/claude {items:[{span,class,reason,source}], replace?:bool}
// Upserts every item. With replace:true, every existing take NOT in this
// batch is deleted first, so the table ends up exactly equal to the batch.
async function bulkTakes(env, b) {
  const items = Array.isArray(b.items) ? b.items : bad('Body must be {"items": [...]}.');
  if (items.length > MAX_BULK) bad(`At most ${MAX_BULK} items per request.`);
  const now = new Date().toISOString();
  const rows = items.map(cleanTake).map(t => ({ ...t, updated_at: now }));
  const spans = new Set(rows.map(r => r.span));
  if (spans.size !== rows.length) bad('The same span appears more than once.');
  const stmts = [];
  if (b.replace === true) {
    stmts.push(env.DB.prepare(
      `DELETE FROM claude_takes WHERE span NOT IN (SELECT json_extract(value, '$.span') FROM json_each(?1))`
    ).bind(JSON.stringify(rows)));
  }
  stmts.push(env.DB.prepare(
    `INSERT INTO claude_takes (span, class, reason, source, updated_at)
     SELECT json_extract(value, '$.span'), json_extract(value, '$.class'), json_extract(value, '$.reason'),
            json_extract(value, '$.source'), json_extract(value, '$.updated_at')
     FROM json_each(?1) WHERE true
     ON CONFLICT(span) DO UPDATE SET class = excluded.class, reason = excluded.reason,
       source = excluded.source, updated_at = excluded.updated_at`
  ).bind(JSON.stringify(rows)));
  const res = await env.DB.batch(stmts);
  const deleted = b.replace === true ? res[0].meta.changes : 0;
  return json({ upserted: rows.length, deleted, updatedAt: now });
}

async function deleteTake(env, span) {
  const res = await env.DB.prepare('DELETE FROM claude_takes WHERE span = ?1').bind(span).run();
  return json({ span, deleted: res.meta.changes > 0 });
}

// --- router -----------------------------------------------------------------

export async function onRequest({ request, env, params }) {
  if (!env.DB) return fail(503, 'No D1 database bound as DB on this deployment.');
  const parts = [].concat(params.path || []);
  const method = request.method;
  const role = roleOf(request, env);
  try {
    const [resource, rawSpan, extra] = parts;
    if (extra !== undefined) return fail(404, 'Not found.');
    const span = rawSpan === undefined ? undefined : checkSpan(decodeURIComponent(rawSpan));

    if (resource === 'whoami' && !span && method === 'GET') return json({ role });
    if (resource === 'notes' && !span && method === 'GET') return await getAll(env);
    if (resource === 'notes' && !span && method === 'POST') { requireRole(role, ['owner']); return await bulkMine(env, await body(request)); }
    if (resource === 'notes' && span && method === 'PUT') { requireRole(role, ['owner']); return await putMine(env, span, await body(request)); }
    if (resource === 'claude' && !span && method === 'POST') { requireRole(role, ['owner', 'agent']); return await bulkTakes(env, await body(request)); }
    if (resource === 'claude' && span && method === 'PUT') { requireRole(role, ['owner', 'agent']); return await putTake(env, span, await body(request)); }
    if (resource === 'claude' && span && method === 'DELETE') { requireRole(role, ['owner', 'agent']); return await deleteTake(env, span); }
    return fail(404, 'Not found.');
  } catch (e) {
    if (e instanceof HttpError) return fail(e.status, e.message);
    console.error(e);
    return fail(500, 'Database error.');
  }
}
