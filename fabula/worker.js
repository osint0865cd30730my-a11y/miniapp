// Fabula — бот каналу @fabula_crime (Cloudflare Worker).
// Щодня за розкладом надсилає власникові чернетку поста з черги queue.json;
// у канал пост іде лише після «✅ Опублікувати».
//
// Змінні воркера (Settings → Variables and Secrets):
//   BOT_TOKEN  — секрет, токен бота з BotFather (у репозиторій НЕ класти)
//   CHANNEL    — @fabula_crime
//   OWNER_ID   — ваш id (бот покаже його на /id)
//   QUEUE_URL  — адреса queue.json на GitHub Pages (старий, публічний спосіб)
//   QUEUE_REPO — приватний репозиторій з чергою, напр. owner/fabula-content (новий спосіб)
//   GH_TOKEN   — секрет: fine-grained токен GitHub лише на читання цього репозиторію (Contents: Read-only)
// Якщо задано QUEUE_REPO і GH_TOKEN, черга й картки беруться з приватного репозиторію,
// а картки Telegram отримує через цей воркер (/c/…?k=…); інакше — як раніше, з QUEUE_URL.
// Прив'язка KV: STATE (сховище fabula-state).
// Тригер Cron: 0 17 * * *  (19:00 за Києвом узимку; з 29 березня — 0 16 * * *).

const KYIV = 'Europe/Kyiv';

const tg = (env, method, body) =>
  fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/${method}`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(body),
  }).then((r) => r.json());

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

async function webhookSecret(token) {
  const h = await crypto.subtle.digest('SHA-256', new TextEncoder().encode('fabula:' + token));
  return [...new Uint8Array(h)].map((b) => b.toString(16).padStart(2, '0')).join('').slice(0, 48);
}

function kyivDate(d = new Date()) {
  return new Intl.DateTimeFormat('en-CA', { timeZone: KYIV, year: 'numeric', month: '2-digit', day: '2-digit' }).format(d);
}

const privateMode = (env) => !!(env.QUEUE_REPO && env.GH_TOKEN);
let ORIGIN = '';

// Файл із приватного репозиторію (GitHub API, «сирий» вміст).
function repoFile(env, path) {
  const p = path.split('/').map(encodeURIComponent).join('/');
  return fetch(`https://api.github.com/repos/${env.QUEUE_REPO}/contents/${p}`, {
    headers: { authorization: 'Bearer ' + env.GH_TOKEN, accept: 'application/vnd.github.raw', 'user-agent': 'fabula-bot' },
    cf: { cacheTtl: 0 },
  });
}

async function loadQueue(env) {
  const r = privateMode(env)
    ? await repoFile(env, 'queue.json')
    : await fetch(env.QUEUE_URL + '?t=' + Date.now(), { cf: { cacheTtl: 0 } });
  if (!r.ok) throw new Error('queue.json: HTTP ' + r.status);
  return (await r.json()).posts || [];
}

async function hmac(env, s) {
  const h = await crypto.subtle.digest('SHA-256', new TextEncoder().encode('fabula-card:' + env.BOT_TOKEN + ':' + s));
  return [...new Uint8Array(h)].map((b) => b.toString(16).padStart(2, '0')).join('').slice(0, 20);
}

// Адреса картки (стара схема прев'ю; лишено для /c/ і сумісності).
async function cardUrl(env, card) {
  if (!privateMode(env)) return new URL(card, env.QUEUE_URL).href;
  const origin = ORIGIN || (await env.STATE.get('origin')) || '';
  return `${origin}/c/${card.split('/').map(encodeURIComponent).join('/')}?k=${await hmac(env, card)}`;
}

async function setupKey(env) {
  const h = await crypto.subtle.digest('SHA-256', new TextEncoder().encode('fabula-setup:' + env.BOT_TOKEN));
  return [...new Uint8Array(h)].map((b) => b.toString(16).padStart(2, '0')).join('').slice(0, 24);
}

const getState = (env, id) => env.STATE.get('p:' + id); // null | draft | sent | skip
const setState = (env, id, v) => env.STATE.put('p:' + id, v);
const postText = async (env, post) => (await env.STATE.get('t:' + post.id)) || post.text;

// Довжина тексту так, як її рахує Telegram (без HTML-тегів).
const plainLen = (html) => html.replace(/<[^>]+>/g, '').replace(/&(amp|lt|gt|quot|#39);/g, '_').length;

// Картка як справжнє фото, а не прев'ю посилання: у каналі не видно жодної адреси.
// Файл надсилаємо байтами; після першого надсилання беремо file_id з KV.
async function cardPhoto(env, card) {
  const cached = await env.STATE.get('f:' + card);
  if (cached) return { id: cached };
  const r = privateMode(env) ? await repoFile(env, card) : await fetch(new URL(card, env.QUEUE_URL).href, { cf: { cacheTtl: 0 } });
  if (!r.ok) return null;
  return { blob: await r.blob(), name: card.split('/').pop() };
}

async function sendPhoto(env, chat_id, card, caption, reply_markup) {
  const ph = await cardPhoto(env, card);
  if (!ph) return { ok: false, description: 'картку не знайдено: ' + card };
  let r;
  if (ph.id) {
    const body = { chat_id, photo: ph.id };
    if (caption) Object.assign(body, { caption, parse_mode: 'HTML' });
    if (reply_markup) body.reply_markup = reply_markup;
    r = await tg(env, 'sendPhoto', body);
  } else {
    const fd = new FormData();
    fd.append('chat_id', String(chat_id));
    fd.append('photo', ph.blob, ph.name);
    if (caption) { fd.append('caption', caption); fd.append('parse_mode', 'HTML'); }
    if (reply_markup) fd.append('reply_markup', JSON.stringify(reply_markup));
    r = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/sendPhoto`, { method: 'POST', body: fd }).then((x) => x.json());
  }
  if (r.ok && !ph.id && r.result.photo) await env.STATE.put('f:' + card, r.result.photo[r.result.photo.length - 1].file_id);
  return r;
}

// Пост: фото з підписом, якщо текст уміщається в підпис (1024), інакше фото і текст окремим повідомленням.
// Повертає результат повідомлення з кнопками (його id потрібен для чернеток і закріплення).
async function sendPost(env, chat_id, post, text, reply_markup) {
  const plain = { chat_id, text, parse_mode: 'HTML', link_preview_options: { is_disabled: true } };
  if (reply_markup) plain.reply_markup = reply_markup;
  if (!post.card) return tg(env, 'sendMessage', plain);
  if (plainLen(text) <= 1024) {
    const r = await sendPhoto(env, chat_id, post.card, text, reply_markup);
    if (r.ok) return r;
  } else {
    const p = await sendPhoto(env, chat_id, post.card);
    if (!p.ok && String(chat_id) === String(env.OWNER_ID)) await tg(env, 'sendMessage', { chat_id, text: 'Картку не вдалося надіслати: ' + (p.description || '') });
  }
  return tg(env, 'sendMessage', plain);
}

const urlRows = (post) => (post.buttons || []).map((b) => [{ text: b.text, url: b.url }]);
const actionRow = (id) => [
  { text: '✅ Опублікувати', callback_data: 'pub:' + id },
  { text: '🔁 Інший', callback_data: 'alt:' + id },
  { text: '✖ Пропустити', callback_data: 'skip:' + id },
];
const editRow = (id) => [{ text: '✏️ Редагувати текст', callback_data: 'edit:' + id }];

async function sendDraft(env, post, note = '') {
  const head = `🗂 <b>Чернетка Fabula</b> · ${esc(post.rubric || '')} · ${post.date || 'резерв'}${note ? '\n' + esc(note) : ''}`;
  const text = await postText(env, post);
  // Заголовок чернетки — окремим повідомленням: так чернетка виглядає точно як пост у каналі.
  await tg(env, 'sendMessage', { chat_id: env.OWNER_ID, text: head, parse_mode: 'HTML' });
  const r = await sendPost(env, env.OWNER_ID, post, text, { inline_keyboard: [actionRow(post.id), editRow(post.id), ...urlRows(post)] });
  if (r.ok) {
    await env.STATE.put('d:' + r.result.message_id, post.id, { expirationTtl: 60 * 60 * 24 * 21 });
    await setState(env, post.id, 'draft');
  }
  if (post.poll) {
    await tg(env, 'sendMessage', {
      chat_id: env.OWNER_ID,
      parse_mode: 'HTML',
      text: `📊 <b>Після поста піде опитування:</b> ${esc(post.poll.q)}\n` + post.poll.options.map((o, i) => `${i + 1}. ${esc(o)}`).join('\n'),
    });
  }
  return r;
}

async function publish(env, post) {
  const rows = urlRows(post);
  const r = await sendPost(env, env.CHANNEL, post, await postText(env, post), rows.length ? { inline_keyboard: rows } : null);
  if (!r.ok) return r;
  if (post.poll) {
    await tg(env, 'sendPoll', {
      chat_id: env.CHANNEL,
      question: post.poll.q,
      options: post.poll.options.map((text) => ({ text })),
      is_anonymous: true,
    });
  }
  if (post.pin) await tg(env, 'pinChatMessage', { chat_id: env.CHANNEL, message_id: r.result.message_id, disable_notification: true });
  await setState(env, post.id, 'sent');
  return r;
}

async function nextReserve(env, posts, exceptId) {
  for (const p of posts) {
    if (p.date || p.id === exceptId || p.pin) continue;
    if (!(await getState(env, p.id))) return p;
  }
  return null;
}

// Telegram entities → HTML (для заміни тексту чернетки відповіддю).
function entitiesToHtml(text, entities = []) {
  const open = {}, close = {};
  const tag = (e) => {
    switch (e.type) {
      case 'bold': return ['<b>', '</b>'];
      case 'italic': return ['<i>', '</i>'];
      case 'underline': return ['<u>', '</u>'];
      case 'strikethrough': return ['<s>', '</s>'];
      case 'code': return ['<code>', '</code>'];
      case 'blockquote': return ['<blockquote>', '</blockquote>'];
      case 'expandable_blockquote': return ['<blockquote expandable>', '</blockquote>'];
      case 'text_link': return [`<a href="${esc(e.url)}">`, '</a>'];
      default: return null;
    }
  };
  for (const e of entities) {
    const t = tag(e);
    if (!t) continue;
    (open[e.offset] ||= []).push(t[0]);
    (close[e.offset + e.length] ||= []).unshift(t[1]);
  }
  let out = '';
  for (let i = 0; i <= text.length; i++) {
    if (close[i]) out += close[i].join('');
    if (open[i]) out += open[i].join('');
    if (i < text.length) out += esc(text[i]);
  }
  return out;
}

async function onCallback(env, cq) {
  const [act, id] = String(cq.data || '').split(':');
  const msg = cq.message;
  if (String(cq.from.id) !== String(env.OWNER_ID)) return tg(env, 'answerCallbackQuery', { callback_query_id: cq.id });
  const posts = await loadQueue(env);
  const post = posts.find((p) => p.id === id);
  if (!post) return tg(env, 'answerCallbackQuery', { callback_query_id: cq.id, text: 'Поста немає в черзі', show_alert: true });
  const done = (label) => tg(env, 'editMessageReplyMarkup', {
    chat_id: msg.chat.id, message_id: msg.message_id,
    reply_markup: { inline_keyboard: [[{ text: label, callback_data: 'noop' }]] },
  });
  if (act === 'pub') {
    if ((await getState(env, id)) === 'sent') return tg(env, 'answerCallbackQuery', { callback_query_id: cq.id, text: 'Уже опубліковано' });
    const r = await publish(env, post);
    if (!r.ok) return tg(env, 'answerCallbackQuery', { callback_query_id: cq.id, text: 'Помилка: ' + (r.description || ''), show_alert: true });
    await done('✅ Опубліковано');
    return tg(env, 'answerCallbackQuery', { callback_query_id: cq.id, text: 'Опубліковано' });
  }
  if (act === 'edit') {
    // Поточний текст окремим повідомленням: скопіювати, виправити, надіслати відповіддю на нього.
    await tg(env, 'answerCallbackQuery', { callback_query_id: cq.id });
    await tg(env, 'sendMessage', { chat_id: msg.chat.id, parse_mode: 'HTML', text: '✏️ <b>Редагування.</b> Нижче — поточний текст поста. Скопіюйте його (утримуйте повідомлення → «Копіювати»), виправте і надішліть <b>відповіддю на нього</b>. Жирний, курсив і посилання зберігаються; картка й кнопки не зміняться.' });
    const r = await tg(env, 'sendMessage', { chat_id: msg.chat.id, text: await postText(env, post), parse_mode: 'HTML', link_preview_options: { is_disabled: true },
      reply_markup: { force_reply: true, input_field_placeholder: 'Виправлений текст поста' } });
    if (r.ok) await env.STATE.put('d:' + r.result.message_id, id, { expirationTtl: 60 * 60 * 24 * 21 });
    return;
  }
  if (act === 'skip') {
    await setState(env, id, 'skip');
    await done('✖ Пропущено');
    return tg(env, 'answerCallbackQuery', { callback_query_id: cq.id });
  }
  if (act === 'alt') {
    await setState(env, id, 'skip');
    await done('🔁 Замінено');
    const alt = await nextReserve(env, posts, id);
    await tg(env, 'answerCallbackQuery', { callback_query_id: cq.id });
    if (!alt) return tg(env, 'sendMessage', { chat_id: env.OWNER_ID, text: 'У резерві черги поки немає постів.' });
    return sendDraft(env, alt, 'Замість «' + (post.rubric || id) + '»');
  }
  return tg(env, 'answerCallbackQuery', { callback_query_id: cq.id });
}

async function onMessage(env, m) {
  const isOwner = String(m.from && m.from.id) === String(env.OWNER_ID);
  const text = (m.text || '').trim();
  if (text === '/id') return tg(env, 'sendMessage', { chat_id: m.chat.id, text: String(m.from.id) });
  if (isOwner && text === '/setup') return tg(env, 'sendMessage', { chat_id: m.chat.id, text: 'Адреса налаштування (лише для вас):\n' + (ORIGIN || 'https://<адреса воркера>') + '/setup?key=' + (await setupKey(env)), link_preview_options: { is_disabled: true } });
  if (!isOwner) {
    return tg(env, 'sendMessage', {
      chat_id: m.chat.id,
      text: 'Це службовий бот каналу Fabula. Справжні кримінальні справи — у каналі.',
      reply_markup: { inline_keyboard: [[{ text: 'Відкрити Fabula', url: 'https://t.me/' + String(env.CHANNEL).replace('@', '') }]] },
    });
  }
  // Відповідь на чернетку новим текстом — замінити текст поста.
  if (m.reply_to_message && m.text) {
    const id = await env.STATE.get('d:' + m.reply_to_message.message_id);
    if (id) {
      const html = entitiesToHtml(m.text, m.entities);
      await env.STATE.put('t:' + id, html);
      const posts = await loadQueue(env);
      const post = posts.find((p) => p.id === id);
      if (post) await sendDraft(env, post, 'Оновлений текст');
      return;
    }
  }
  const posts = await loadQueue(env);
  if (text === '/zaraz') {
    const today = posts.filter((p) => p.date === kyivDate());
    if (!today.length) {
      const r = await nextReserve(env, posts);
      return r ? sendDraft(env, r, 'На сьогодні в черзі нічого не заплановано — пост із резерву') : tg(env, 'sendMessage', { chat_id: m.chat.id, text: 'На сьогодні в черзі поста немає, резерв порожній.' });
    }
    for (const p of today) await sendDraft(env, p);
    return;
  }
  if (text === '/rezerv') {
    const p = await nextReserve(env, posts);
    return p ? sendDraft(env, p) : tg(env, 'sendMessage', { chat_id: m.chat.id, text: 'Резерв порожній.' });
  }
  if (text === '/pin') {
    const p = posts.find((x) => x.pin);
    return p ? sendDraft(env, p, 'Закріплений пост') : tg(env, 'sendMessage', { chat_id: m.chat.id, text: 'У черзі немає поста для закріплення.' });
  }
  // /fabula і все інше — стан черги.
  const today = kyivDate();
  const ahead = posts.filter((p) => p.date && p.date >= today);
  let reserve = 0;
  for (const p of posts) if (!p.date && !p.pin && !(await getState(env, p.id))) reserve++;
  const lines = [];
  for (const p of ahead.slice(0, 7)) lines.push(`${p.date} · ${esc(p.rubric || '')} · ${(await getState(env, p.id)) || 'у черзі'}`);
  return tg(env, 'sendMessage', {
    chat_id: m.chat.id,
    parse_mode: 'HTML',
    text: `<b>Fabula</b> · канал ${esc(env.CHANNEL)}\nПостів попереду: ${ahead.length} · у резерві: ${reserve}\n\n${lines.join('\n') || 'Черга порожня'}\n\n/zaraz — чернетка на сьогодні\n/rezerv — пост із резерву\n/pin — закріплений пост`,
  });
}

async function daily(env) {
  const posts = await loadQueue(env);
  const today = kyivDate();
  const due = [];
  for (const p of posts) if (p.date === today && !(await getState(env, p.id))) due.push(p);
  for (const p of due) await sendDraft(env, p);
  // На сьогодні нічого не заплановано — канал не мовчить: чернетка з резерву.
  let reserveUsed = null;
  if (!due.length && !posts.some((p) => p.date === today)) {
    reserveUsed = await nextReserve(env, posts);
    if (reserveUsed) await sendDraft(env, reserveUsed, 'На сьогодні в черзі нічого не заплановано — пост із резерву');
  }
  const first = posts.filter((p) => p.date && p.date > today).map((p) => p.date).sort()[0];
  if (!due.length && !reserveUsed && !posts.some((p) => p.date === today)) {
    await tg(env, 'sendMessage', { chat_id: env.OWNER_ID, text: `Fabula: на сьогодні поста немає, резерв порожній.${first ? ' Найближчий пост у черзі — ' + first + '.' : ' Черга порожня.'}` });
  }
  // Попередження наперед: дні без поста на найближчі три дні.
  const gaps = [];
  for (let i = 1; i <= 3; i++) {
    const d = kyivDate(new Date(Date.now() + i * 864e5));
    if (!posts.some((p) => p.date === d)) gaps.push(d);
  }
  let reserve = 0;
  for (const p of posts) if (!p.date && !p.pin && p !== reserveUsed && !(await getState(env, p.id))) reserve++;
  if (gaps.length > reserve) {
    await tg(env, 'sendMessage', { chat_id: env.OWNER_ID, text: `Fabula: без поста в черзі ${gaps.join(', ')}; у резерві ${reserve}. Час поповнити.` });
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    ORIGIN = url.origin;
    // Картка з приватного репозиторію для прев'ю в Telegram: лише з правильним підписом.
    if (url.pathname.startsWith('/c/') && request.method === 'GET') {
      if (!privateMode(env)) return new Response('Not found', { status: 404 });
      const card = url.pathname.slice(3).split('/').map(decodeURIComponent).join('/');
      if (!/^cards\/[\w.-]+\.(jpg|jpeg|png)$/i.test(card) || url.searchParams.get('k') !== (await hmac(env, card))) return new Response('Not found', { status: 404 });
      const r = await repoFile(env, card);
      if (!r.ok) return new Response('Not found', { status: 404 });
      return new Response(r.body, { headers: { 'content-type': /png$/i.test(card) ? 'image/png' : 'image/jpeg', 'cache-control': 'public, max-age=31536000, immutable' } });
    }
    if (url.pathname === '/setup') {
      // Після першого налаштування (OWNER_ID вписано) — лише з ключем: /setup?key=… (адресу дає команда /setup у боті).
      if (env.OWNER_ID && url.searchParams.get('key') !== (await setupKey(env))) return new Response('Not found', { status: 404 });
      await env.STATE.put('origin', url.origin);
      const secret = await webhookSecret(env.BOT_TOKEN);
      const wh = await tg(env, 'setWebhook', { url: url.origin + '/hook', secret_token: secret, allowed_updates: ['message', 'callback_query'] });
      const cmd = await tg(env, 'setMyCommands', {
        commands: [
          { command: 'fabula', description: 'Стан черги' },
          { command: 'zaraz', description: 'Чернетка на сьогодні' },
          { command: 'rezerv', description: 'Пост із резерву' },
          { command: 'pin', description: 'Закріплений пост' },
        ],
        scope: { type: 'chat', chat_id: Number(env.OWNER_ID) || 0 },
      });
      // Поки OWNER_ID не вписано: підказати id власника каналу (creator) з адміністраторів.
      let ownerHint = null;
      if (!env.OWNER_ID && env.CHANNEL) {
        const adm = await tg(env, 'getChatAdministrators', { chat_id: env.CHANNEL });
        const creator = adm.ok && adm.result.find((a) => a.status === 'creator');
        ownerHint = creator ? String(creator.user.id) : (adm.description || null);
      }
      let queue = null;
      try { queue = (await loadQueue(env)).length; } catch (e) { queue = String(e.message); }
      return Response.json({ webhook: wh.ok, commands: cmd.ok, channel: env.CHANNEL || null, owner: !!env.OWNER_ID, owner_hint: ownerHint, kv: !!env.STATE, queue, source: privateMode(env) ? 'private repo ' + env.QUEUE_REPO : 'QUEUE_URL' });
    }
    if (url.pathname === '/hook' && request.method === 'POST') {
      if (request.headers.get('X-Telegram-Bot-Api-Secret-Token') !== (await webhookSecret(env.BOT_TOKEN))) return new Response('forbidden', { status: 403 });
      if (privateMode(env) && !(await env.STATE.get('origin'))) await env.STATE.put('origin', url.origin);
      const u = await request.json();
      try {
        if (u.callback_query) await onCallback(env, u.callback_query);
        else if (u.message && u.message.chat.type === 'private') await onMessage(env, u.message);
      } catch (e) {
        if (env.OWNER_ID) await tg(env, 'sendMessage', { chat_id: env.OWNER_ID, text: 'Fabula: помилка — ' + e.message });
      }
      return new Response('ok');
    }
    return new Response('Fabula bot');
  },
  async scheduled(event, env, ctx) {
    ctx.waitUntil(daily(env).catch((e) => tg(env, 'sendMessage', { chat_id: env.OWNER_ID, text: 'Fabula: помилка розкладу — ' + e.message })));
  },
};
