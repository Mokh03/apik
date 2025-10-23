// Point to your n8n webhook. With nginx proxy, /api/* goes to n8n:5678/*.
const WEBHOOK = '/api/webhook-test/main-agent'; // or '/api/webhook/main-agent'

const $ = (s) => document.querySelector(s);
const out = $('#out');
const statusEl = $('#status');
const sendBtn = $('#send');

function setLoading(on) {
  sendBtn.classList.toggle('loading', on);
  sendBtn.disabled = on;
}

function render(data, httpStatus) {
  statusEl.classList.remove('ok', 'err');
  if (httpStatus >= 200 && httpStatus < 300) {
    statusEl.classList.add('ok');
    statusEl.textContent = `HTTP ${httpStatus}`;
  } else {
    statusEl.classList.add('err');
    statusEl.textContent = `HTTP ${httpStatus}`;
  }

  // Clear
  out.innerHTML = '';

  // Try to interpret your Respond node's JSON:
  // { result:'answer', text:'...' } or { result:'email', ok:true/false, to:[], subject:'...' }
  const pre = document.createElement('pre');

  try {
    if (typeof data === 'string') {
      // maybe plain text
      pre.textContent = data;
      out.append(pre);
      return;
    }

    if (data && typeof data === 'object') {
      // pretty UI for well-known shapes
      const tag = document.createElement('div');
      tag.className = 'tag';

      if (data.result === 'email') {
        tag.textContent = data.ok ? 'EMAIL • SENT' : 'EMAIL • FAILED';
        out.append(tag);

        const lines = [];
        lines.push(`To: ${Array.isArray(data.to) ? data.to.join(', ') : (data.to || '')}`);
        if (data.subject) lines.push(`Subject: ${data.subject}`);
        if (data.body_text) lines.push(`\n${data.body_text}`);
        if (data.error)     lines.push(`\nError: ${data.error}`);
        pre.textContent = lines.join('\n');
        out.append(pre);
        return;
      }

      if (data.result === 'answer' && data.text) {
        tag.textContent = 'ANSWER';
        out.append(tag);

        const p = document.createElement('pre');
        p.className = 'answer';
        p.textContent = data.text;
        out.append(p);
        return;
      }

      // fallback: pretty print whatever JSON came back
      pre.textContent = JSON.stringify(data, null, 2);
      out.append(pre);
      return;
    }

    // unknown — print raw
    pre.textContent = String(data);
    out.append(pre);
  } catch (e) {
    statusEl.classList.add('err');
    pre.textContent = 'Render error: ' + e.message;
    out.append(pre);
  }
}

async function send() {
  const message = $('#msg').value.trim();
  if (!message) return;

  setLoading(true);
  statusEl.textContent = 'Sending...';

  try {
    const res = await fetch(WEBHOOK, {
      method:'POST',
      headers:{ 'Content-Type':'application/json' },
      body: JSON.stringify({ message })
    });

    const text = await res.text();
    let payload;
    try { payload = JSON.parse(text); } catch { payload = text; }

    render(payload, res.status);
  } catch (err) {
    render({ result:'error', error: String(err) }, 0);
  } finally {
    setLoading(false);
  }
}

// UI wiring
$('#send').addEventListener('click', send);
$('#clear').addEventListener('click', () => {
  $('#msg').value = '';
  out.innerHTML = '<pre class="empty">No output yet.</pre>';
  statusEl.textContent = '';
});
document.addEventListener('keydown', (e) => {
  if (e.ctrlKey && e.key === 'Enter') send();
});
