const input = document.getElementById('barcodeInput');
const results = document.getElementById('results');

let debounceTimer = null;
let currentArticle = null; // article backing whatever is currently rendered

function emptyState() {
  results.innerHTML = '<div class="empty-state">Aguardando leitura de barcode</div>';
  currentArticle = null;
}

function notFound(barcode) {
  results.innerHTML =
    '<div class="not-found">Nenhum artigo encontrado para o barcode <strong>' +
    escapeHtml(barcode) + '</strong></div>';
  currentArticle = null;
}

function noMapping(barcode, article) {
  results.innerHTML =
    '<div class="no-mapping">Artigo <strong>' + escapeHtml(article) +
    '</strong> encontrado, mas ainda sem PT associado. Peça para adicionarem este mapeamento.</div>';
  currentArticle = null;
}

function escapeHtml(str) {
  const div = document.createElement('div');
  div.textContent = str;
  return div.innerHTML;
}

function renderFound(barcode, article, pts) {
  currentArticle = article;

  let html = '';
  html += '<div class="article-card">';
  html += '  <div><p class="label">Artigo (BD MCAT)</p><p class="value">' + escapeHtml(article) + '</p></div>';
  html += '  <div class="barcode-tag">barcode ' + escapeHtml(barcode) + '</div>';
  html += '</div>';
  html += '<p class="section-label">PTs associados</p>';
  html += '<div class="pt-list">';
  pts.forEach(function (p) {
    html += '<div class="pt-row" data-pt="' + escapeHtml(p.pt) + '">';
    html += '  <div class="pt-main"><span class="pt-id">PT ' + escapeHtml(p.pt) +
      '</span><span class="pt-sample">Sample atual: <strong>' + p.sample_count + '</strong> / 1000</span></div>';
    html += '  <div class="pt-actions">';
    html += '    <button class="btn-add" data-action="add" data-pt="' + escapeHtml(p.pt) + '">' +
      '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><line x1="12" y1="5" x2="12" y2="19"></line><line x1="5" y1="12" x2="19" y2="12"></line></svg>Add sample</button>';
    html += '    <button class="btn-print" data-action="print" data-pt="' + escapeHtml(p.pt) + '">' +
      '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 6 2 18 2 18 9"></polyline><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"></path><rect x="6" y="14" width="12" height="8"></rect></svg>Print label</button>';
    html += '  </div>';
    html += '</div>';
  });
  html += '</div>';
  html += '<div id="toast"></div>';
  results.innerHTML = html;
}

function showToast(message) {
  const toast = document.getElementById('toast');
  if (toast) {
    toast.innerHTML = '<div class="toast">' + escapeHtml(message) + '</div>';
  }
}

async function lookup(barcode) {
  results.innerHTML = '<div class="empty-state">A procurar...</div>';
  try {
    const resp = await fetch('/api/scan/' + encodeURIComponent(barcode));
    const data = await resp.json();

    if (data.status === 'article_not_found') {
      notFound(barcode);
    } else if (data.status === 'no_mapping') {
      noMapping(barcode, data.article);
    } else if (data.status === 'found') {
      renderFound(barcode, data.article, data.pts);
    }
  } catch (err) {
    results.innerHTML = '<div class="not-found">Erro de ligação ao servidor.</div>';
  }
}

async function addSample(pt) {
  if (!currentArticle) return;
  try {
    const resp = await fetch('/api/samples', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ article: currentArticle, pt: pt }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      showToast(data.error || 'Não foi possível adicionar sample.');
      return;
    }
    await lookup(input.value.trim());
    const row = document.querySelector('.pt-row[data-pt="' + pt + '"]');
    if (row) {
      row.classList.add('just-added');
      setTimeout(function () { row.classList.remove('just-added'); }, 900);
    }
  } catch (err) {
    showToast('Erro de ligação ao servidor.');
  }
}

async function printLabel(pt) {
  if (!currentArticle) return;
  try {
    const resp = await fetch('/api/labels', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ article: currentArticle, pt: pt }),
    });
    const data = await resp.json();

    if (resp.status === 501) {
      showToast(data.warning + ' (etiqueta gerada abaixo)');
    } else if (!resp.ok) {
      showToast(data.error || 'Não foi possível gerar a etiqueta.');
      return;
    }

    const label = data.label;
    document.getElementById('lpPt').textContent = 'PT ' + label.pt;
    document.getElementById('lpSample').textContent = label.sample;
    document.getElementById('lpBarcode').textContent = label.barcode;
    const panel = document.getElementById('labelPreview');
    panel.classList.add('show');
    clearTimeout(panel._hideTimer);
    panel._hideTimer = setTimeout(function () { panel.classList.remove('show'); }, 3200);
  } catch (err) {
    showToast('Erro de ligação ao servidor.');
  }
}

results.addEventListener('click', function (event) {
  const button = event.target.closest('button[data-action]');
  if (!button) return;
  const pt = button.getAttribute('data-pt');
  if (button.getAttribute('data-action') === 'add') {
    addSample(pt);
  } else if (button.getAttribute('data-action') === 'print') {
    printLabel(pt);
  }
});

input.addEventListener('input', function () {
  clearTimeout(debounceTimer);
  const val = input.value.trim();
  if (val.length === 0) {
    emptyState();
    return;
  }
  debounceTimer = setTimeout(function () { lookup(val); }, 250);
});

input.addEventListener('keydown', function (event) {
  if (event.key === 'Enter') {
    clearTimeout(debounceTimer);
    const val = input.value.trim();
    if (val.length > 0) lookup(val);
  }
});

emptyState();
input.focus();
