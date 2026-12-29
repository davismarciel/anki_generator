(() => {
  const form = document.querySelector('#deck-form');
  if (!form) return;

  const STORAGE_KEY = 'anki-generator:draft:v2';
  const cards = document.querySelector('#cards');
  const deckName = document.querySelector('#deck_name');
  const delimiter = document.querySelector('#delimiter');
  const hasHeader = document.querySelector('#has_header');
  const duplicatePolicy = document.querySelector('#duplicate_policy');
  const generateButton = document.querySelector('#generate-button');
  const buttonLabel = generateButton.querySelector('.button-label');
  const errorNotice = document.querySelector('#error-notice');
  const errorMessage = document.querySelector('#error-message');
  const successNotice = document.querySelector('#success-notice');
  const successMessage = document.querySelector('#success-message');
  const downloadAgain = document.querySelector('#download-again');
  const fileInput = document.querySelector('#file-input');
  const detectedSeparator = document.querySelector('#detected-separator');
  const draftStatus = document.querySelector('#draft-status');
  const theme = document.querySelector('#theme');
  const fontSize = document.querySelector('#font_size');
  const cardPreview = document.querySelector('#card-preview');

  let debounceTimer;
  let previewController;
  let currentPreview = null;
  let currentDownload = null;
  let saveStatusTimer;

  const persistedNames = [
    'deck_name', 'cards', 'delimiter', 'has_header', 'duplicate_policy',
    'note_type', 'tags', 'subdeck', 'theme', 'font_size',
  ];

  function formSnapshot() {
    const snapshot = {};
    for (const name of persistedNames) {
      const field = form.elements.namedItem(name);
      snapshot[name] = field.type === 'checkbox' ? field.checked : field.value;
    }
    return snapshot;
  }

  function saveDraft() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(formSnapshot()));
      draftStatus.textContent = 'Rascunho salvo agora';
      window.clearTimeout(saveStatusTimer);
      saveStatusTimer = window.setTimeout(() => {
        draftStatus.textContent = 'Rascunho salvo neste navegador';
      }, 1600);
    } catch (_error) {
      draftStatus.textContent = 'Não foi possível salvar o rascunho';
    }
  }

  function restoreDraft() {
    if (form.dataset.hasServerData === 'true') return;
    try {
      const draft = JSON.parse(localStorage.getItem(STORAGE_KEY));
      if (!draft) return;
      for (const name of persistedNames) {
        const field = form.elements.namedItem(name);
        if (!field || !(name in draft)) continue;
        if (field.type === 'checkbox') field.checked = Boolean(draft[name]);
        else field.value = draft[name];
      }
    } catch (_error) {
      localStorage.removeItem(STORAGE_KEY);
    }
  }

  function requestPayload() {
    return {
      cards: cards.value,
      delimiter: delimiter.value,
      has_header: hasHeader.checked,
      duplicate_policy: duplicatePolicy.value,
    };
  }

  function setBusy(isBusy) {
    generateButton.classList.toggle('is-loading', isBusy);
    generateButton.setAttribute('aria-busy', String(isBusy));
    generateButton.disabled = isBusy || !currentPreview?.can_export;
  }

  function hideError() {
    errorNotice.classList.add('is-hidden');
    errorMessage.textContent = '';
  }

  function showError(message, focus = false) {
    errorMessage.textContent = message;
    errorNotice.classList.remove('is-hidden');
    successNotice.classList.add('is-hidden');
    if (focus) errorNotice.focus();
  }

  function renderCardPreview(rows) {
    const first = rows.find((row) => row.exportable);
    document.querySelector('#preview-front').textContent = first?.front || 'Seu primeiro card aparecerá aqui';
    document.querySelector('#preview-back').textContent = first?.back || 'Depois da validação';
  }

  function renderPreview(result) {
    currentPreview = result;
    document.querySelector('#valid-count').textContent = result.valid_count;
    document.querySelector('#invalid-count').textContent = result.invalid_count;
    document.querySelector('#duplicate-count').textContent = result.duplicate_count;
    detectedSeparator.textContent = result.rows.length
      ? `Separador: ${result.delimiter_label}`
      : 'Aguardando dados';
    cards.setAttribute('aria-invalid', String(result.invalid_count > 0));
    renderCardPreview(result.rows);
    generateButton.disabled = !result.can_export;
    buttonLabel.textContent = result.can_export ? 'Baixar deck .apkg' : 'Validar e baixar deck';
  }

  async function refreshPreview() {
    window.clearTimeout(debounceTimer);
    previewController?.abort();
    previewController = new AbortController();
    try {
      const response = await fetch(form.dataset.previewUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(requestPayload()),
        signal: previewController.signal,
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || 'Não foi possível validar os cards.');
      renderPreview(payload);
      return payload;
    } catch (error) {
      if (error.name === 'AbortError') return null;
      currentPreview = null;
      generateButton.disabled = true;
      const message = error instanceof TypeError
        ? 'Servidor desconectado. Execute “uv run app.py” e recarregue a página.'
        : error.message;
      showError(message);
      return null;
    }
  }

  function schedulePreview() {
    window.clearTimeout(debounceTimer);
    debounceTimer = window.setTimeout(refreshPreview, 220);
  }

  function triggerDownload(download) {
    const link = document.createElement('a');
    link.href = download.url;
    link.download = download.filename;
    document.body.append(link);
    link.click();
    link.remove();
  }

  function updateCardAppearance() {
    cardPreview.dataset.theme = theme.value;
    const size = Math.min(64, Math.max(18, Number(fontSize.value) || 34));
    const previewSize = Math.max(18, Math.min(28, size * 0.68));
    document.querySelector('#preview-front').style.fontSize = `${previewSize}px`;
  }

  form.addEventListener('input', (event) => {
    saveDraft();
    if (event.target === cards) schedulePreview();
    if (event.target === fontSize) updateCardAppearance();
    hideError();
    successNotice.classList.add('is-hidden');
  });

  form.addEventListener('change', (event) => {
    saveDraft();
    if ([delimiter, hasHeader, duplicatePolicy].includes(event.target)) schedulePreview();
    if (event.target === theme) updateCardAppearance();
  });

  document.querySelector('#use-example').addEventListener('click', () => {
    cards.value = '안녕하세요,olá\n감사합니다,obrigado(a)\n학교,escola\n친구,amigo(a)';
    delimiter.value = 'comma';
    hasHeader.checked = false;
    saveDraft();
    refreshPreview();
    cards.focus();
  });

  fileInput.addEventListener('change', async () => {
    const [file] = fileInput.files;
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) {
      showError('O arquivo ultrapassa o limite de 5 MB.', true);
      fileInput.value = '';
      return;
    }
    try {
      cards.value = await file.text();
      if (file.name.toLowerCase().endsWith('.tsv')) delimiter.value = 'tab';
      else delimiter.value = 'auto';
      saveDraft();
      await refreshPreview();
      cards.focus();
    } catch (_error) {
      showError('Não foi possível ler este arquivo.', true);
    } finally {
      fileInput.value = '';
    }
  });

  document.querySelector('#clear-form').addEventListener('click', () => {
    if (cards.value && !window.confirm('Limpar o rascunho e começar outro deck?')) return;
    localStorage.removeItem(STORAGE_KEY);
    form.reset();
    deckName.value = 'Idioma — Estudos';
    cards.value = '';
    hideError();
    successNotice.classList.add('is-hidden');
    currentDownload = null;
    updateCardAppearance();
    refreshPreview();
    deckName.focus();
  });

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    hideError();
    successNotice.classList.add('is-hidden');

    const result = await refreshPreview();
    if (!deckName.value.trim()) {
      showError('Dê um nome ao deck antes de exportar.', true);
      deckName.focus();
      return;
    }
    if (!result?.can_export) {
      const message = result?.invalid_count
        ? `Corrija ${result.invalid_count} linha(s) antes de exportar.`
        : 'Adicione pelo menos um card válido antes de exportar.';
      showError(message, true);
      return;
    }

    setBusy(true);
    buttonLabel.textContent = 'Gerando deck…';
    try {
      const response = await fetch(form.action, {
        method: 'POST',
        headers: { 'X-Requested-With': 'fetch' },
        body: new FormData(form),
      });
      if (!response.ok) {
        const payload = await response.json();
        if (payload.preview) renderPreview(payload.preview);
        throw new Error(payload.error || 'Não foi possível gerar o deck.');
      }

      const blob = await response.blob();
      const encodedFilename = response.headers.get('X-Deck-Filename') || 'deck.apkg';
      const filename = decodeURIComponent(encodedFilename);
      const cardCount = Number(response.headers.get('X-Deck-Card-Count')) || result.valid_count;

      if (currentDownload) URL.revokeObjectURL(currentDownload.url);
      currentDownload = { url: URL.createObjectURL(blob), filename };
      triggerDownload(currentDownload);

      successMessage.textContent = `${cardCount} card${cardCount === 1 ? '' : 's'} em ${filename}.`;
      successNotice.classList.remove('is-hidden');
      successNotice.focus();
    } catch (error) {
      showError(error.message, true);
    } finally {
      setBusy(false);
      buttonLabel.textContent = currentPreview?.can_export ? 'Baixar deck .apkg' : 'Validar e baixar deck';
    }
  });

  downloadAgain.addEventListener('click', () => {
    if (currentDownload) triggerDownload(currentDownload);
  });

  window.addEventListener('pagehide', () => {
    if (currentDownload) URL.revokeObjectURL(currentDownload.url);
  });

  restoreDraft();
  updateCardAppearance();
  refreshPreview();
})();
