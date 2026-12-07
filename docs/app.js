/* TailTales — static story feed. Vanilla JS, no dependencies, no CDN.
   Reads docs/data.json (same directory). All DOM writes use textContent
   so token names with special characters cannot break the page. */
(function () {
  'use strict';

  var feedEl = document.getElementById('story-feed');
  var errEl = document.getElementById('feed-error');

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = text;
    return n;
  }

  function showError(msg) {
    errEl.hidden = false;
    errEl.textContent = msg;
  }

  /* ---------- hand-rolled canvas line chart ---------- */
  function drawChart(canvas, values, label) {
    var dpr = window.devicePixelRatio || 1;
    var w = canvas.clientWidth || canvas.parentElement.clientWidth || 600;
    var h = 140;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    var ctx = canvas.getContext('2d');
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, w, h);
    if (!values || values.length < 2) return;

    var min = Math.min.apply(null, values);
    var max = Math.max.apply(null, values);
    var span = (max - min) || 1;
    var padL = 8, padR = 8, padT = 18, padB = 20;
    var iw = w - padL - padR, ih = h - padT - padB;
    function X(i) { return padL + (i / (values.length - 1)) * iw; }
    function Y(v) { return padT + (1 - (v - min) / span) * ih; }

    // gridlines
    ctx.strokeStyle = 'rgba(154,167,180,0.18)';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(padL, padT + ih * 0.5); ctx.lineTo(padL + iw, padT + ih * 0.5);
    ctx.moveTo(padL, padT); ctx.lineTo(padL + iw, padT);
    ctx.moveTo(padL, padT + ih); ctx.lineTo(padL + iw, padT + ih);
    ctx.stroke();

    // area fill
    var grad = ctx.createLinearGradient(0, padT, 0, padT + ih);
    grad.addColorStop(0, 'rgba(20,241,149,0.28)');
    grad.addColorStop(1, 'rgba(20,241,149,0.0)');
    ctx.beginPath();
    ctx.moveTo(X(0), Y(values[0]));
    for (var i = 1; i < values.length; i++) ctx.lineTo(X(i), Y(values[i]));
    ctx.lineTo(X(values.length - 1), padT + ih);
    ctx.lineTo(X(0), padT + ih);
    ctx.closePath();
    ctx.fillStyle = grad;
    ctx.fill();

    // line
    var up = values[values.length - 1] >= values[0];
    ctx.beginPath();
    ctx.moveTo(X(0), Y(values[0]));
    for (var j = 1; j < values.length; j++) ctx.lineTo(X(j), Y(values[j]));
    ctx.strokeStyle = up ? '#14f195' : '#ff7b72';
    ctx.lineWidth = 2;
    ctx.lineJoin = 'round';
    ctx.stroke();

    // last point
    ctx.beginPath();
    ctx.arc(X(values.length - 1), Y(values[values.length - 1]), 3.5, 0, Math.PI * 2);
    ctx.fillStyle = up ? '#14f195' : '#ff7b72';
    ctx.fill();

    // labels
    ctx.fillStyle = '#9aa7b4';
    ctx.font = '11px -apple-system, "Segoe UI", Roboto, sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText('7d high ' + fmtNum(max), padL, 12);
    ctx.textAlign = 'right';
    ctx.fillText('7d low ' + fmtNum(min), padL + iw, h - 6);
    ctx.textAlign = 'left';
    ctx.fillText(label || '7-day price (USD)', padL, h - 6);
  }

  function fmtNum(v) {
    if (v >= 1000) return '$' + v.toLocaleString('en-US', { maximumFractionDigits: 2 });
    if (v >= 1) return '$' + v.toFixed(2);
    if (v >= 0.01) return '$' + v.toFixed(4);
    return '$' + v.toFixed(6);
  }

  /* ---------- story card ---------- */
  function storyText(s) {
    var lines = [s.headline, '', s.lede, ''];
    (s.bullets || []).forEach(function (b) { lines.push('- ' + b); });
    lines.push('');
    if (s.mint) lines.push('Mint: ' + s.mint);
    if (s.solscan) lines.push(s.solscan);
    lines.push('Data by CoinGecko API — TailTales, snapshot ' + (s.generated_at || '').slice(0, 10));
    return lines.join('\n');
  }

  function buildCard(s) {
    var card = el('article', 'card');
    card.id = 'story-' + s.id;

    card.appendChild(el('span', 'badge', s.type));
    card.appendChild(el('h3', null, s.headline));
    card.appendChild(el('p', 'lede', s.lede));

    var ul = el('ul', 'bullets');
    (s.bullets || []).forEach(function (b) { ul.appendChild(el('li', null, b)); });
    card.appendChild(ul);

    if (s.chart && s.chart.length >= 2) {
      var wrap = el('div', 'chart-wrap');
      var cv = document.createElement('canvas');
      cv.setAttribute('role', 'img');
      cv.setAttribute('aria-label', '7-day price chart for ' + s.headline);
      wrap.appendChild(cv);
      wrap.appendChild(el('p', 'chart-note', '7-day price, USD. Data by CoinGecko API.'));
      card.appendChild(wrap);
      // draw after layout so clientWidth is known
      requestAnimationFrame(function () { drawChart(cv, s.chart, '7-day price (USD)'); });
      window.addEventListener('resize', function () { drawChart(cv, s.chart, '7-day price (USD)'); });
    } else {
      card.appendChild(el('p', 'chart-note', 'No 7-day price chart — this pool is too new for a 7-day history.'));
    }

    if (s.mint) {
      var mintRow = el('div', 'mint-row');
      mintRow.appendChild(el('span', 'mint-label', 'Mint:'));
      mintRow.appendChild(el('code', null, s.mint));
      if (s.solscan) {
        var a = el('a', null, 'View on Solscan');
        a.href = s.solscan;
        a.target = '_blank';
        a.rel = 'noopener noreferrer';
        mintRow.appendChild(a);
      }
      card.appendChild(mintRow);
    }
    if (s.pool) {
      var poolRow = el('div', 'mint-row');
      poolRow.appendChild(el('span', 'mint-label', 'Pool:'));
      var pa = el('a', null, 'View pool on GeckoTerminal');
      pa.href = s.pool;
      pa.target = '_blank';
      pa.rel = 'noopener noreferrer';
      poolRow.appendChild(pa);
      card.appendChild(poolRow);
    }

    var actions = el('div', 'card-actions');
    var copyBtn = el('button', 'btn btn-primary', 'Copy story');
    copyBtn.type = 'button';
    copyBtn.addEventListener('click', function () {
      var text = storyText(s);
      function done() {
        var note = el('span', 'copied', 'Copied!');
        actions.appendChild(note);
        setTimeout(function () { note.remove(); }, 2000);
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done, function () { fallbackCopy(text, done); });
      } else {
        fallbackCopy(text, done);
      }
    });
    actions.appendChild(copyBtn);

    var share = el('a', 'btn', 'Share on X');
    share.href = 'https://twitter.com/intent/tweet?text=' + encodeURIComponent(s.headline + ' — TailTales (Data by CoinGecko API)');
    share.target = '_blank';
    share.rel = 'noopener noreferrer';
    actions.appendChild(share);
    card.appendChild(actions);

    if (s.sources && s.sources.length) {
      card.appendChild(el('p', 'sources', 'Sources: ' + s.sources.join(' · ')));
    }
    return card;
  }

  function fallbackCopy(text, done) {
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand('copy'); } catch (e) { /* clipboard unavailable */ }
    ta.remove();
    done();
  }

  /* ---------- render ---------- */
  function render(data) {
    var meta = data.meta || {};
    var snap = meta.snapshot_date || '—';
    document.getElementById('snapshot-date').textContent = snap;
    document.getElementById('foot-date').textContent = snap;
    var status = document.getElementById('snapshot-status');
    if (meta.sample) {
      status.textContent = 'Sample data — placeholder until the live snapshot lands';
      status.className = 'stat-sub status-sample';
    } else {
      status.textContent = 'Live snapshot · ' + (meta.generated_at || snap);
      status.className = 'stat-sub status-live';
    }

    var b = data.briefing || {};
    document.getElementById('briefing-heading').textContent = b.title || ('Daily Briefing — ' + snap);
    document.getElementById('briefing-summary').textContent = b.summary || '';
    var hl = document.getElementById('briefing-highlights');
    (b.highlights || []).forEach(function (h) { hl.appendChild(el('li', null, h)); });

    var stories = data.stories || [];
    stories.forEach(function (s) { feedEl.appendChild(buildCard(s)); });
    if (!stories.length) showError('No stories in this snapshot yet.');

    var arch = document.getElementById('archive-list');
    (data.archive || stories.map(function (s) {
      return { id: s.id, type: s.type, headline: s.headline, date: snap };
    })).forEach(function (item) {
      var li = el('li');
      li.appendChild(el('span', 'arch-date', item.date || snap));
      li.appendChild(el('span', 'arch-type', item.type || ''));
      var a = el('a', 'arch-headline', item.headline || '');
      a.href = '#story-' + item.id;
      li.appendChild(a);
      arch.appendChild(li);
    });
  }

  fetch('data.json')
    .then(function (r) {
      if (!r.ok) throw new Error('data.json returned HTTP ' + r.status);
      return r.json();
    })
    .then(render)
    .catch(function (err) {
      showError('Could not load data.json (' + err.message + '). ' +
        'Serve this folder over HTTP (python3 -m http.server) or open it on GitHub Pages — ' +
        'browsers block local file fetches from file://.');
      document.getElementById('snapshot-status').textContent = 'Data unavailable';
      document.getElementById('briefing-summary').textContent =
        'The story feed needs data.json. Run a local server in the docs/ folder and reload.';
    });
})();
