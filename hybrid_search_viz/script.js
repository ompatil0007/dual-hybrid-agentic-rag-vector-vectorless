/* ── Agentic RAG — Hybrid Retrieval Lab (Frontend Controller) ─────────────── */
const API = '';   // same-origin (FastAPI serves both /api and the static files)

/* ── Utilities ────────────────────────────────────────────────────────────── */
const $ = id => document.getElementById(id);
const fmt = obj => JSON.stringify(obj, null, 2);

const ALL_AGENTS = [
    'ingestion',
    'chunking',
    'chunk_validation',
    'retrieval',
    'retrieval_validation',
    'answer_generation',
];

function setBadge(el, state, label) {
    if (!el) return;
    el.className = `badge badge-${state}`;
    el.textContent = label;
}

function escapeHtml(value) {
    return String(value ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function showError(message) {
    const banner = $('error-banner');
    const text = $('error-banner-text');
    if (!banner || !text) return;
    text.textContent = message;
    banner.classList.remove('hidden');
}

function clearError() {
    const banner = $('error-banner');
    if (banner) banner.classList.add('hidden');
}

function showInlineError(id, message) {
    const el = $(id);
    if (!el) return;
    el.textContent = message;
    el.classList.remove('hidden');
}

function clearInlineError(id) {
    const el = $(id);
    if (!el) return;
    el.textContent = '';
    el.classList.add('hidden');
}

$('error-banner-close')?.addEventListener('click', clearError);

/* ── Pipeline Agent Visualizer ────────────────────────────────────────────── */
function setAgentState(agent, state, label) {
    const node = $(`agent-${agent}`);
    const stateEl = $(`agent-state-${agent}`);
    if (!node || !stateEl) return;
    node.classList.remove('running', 'pass', 'fail');
    if (state === 'running' || state === 'pass' || state === 'fail') {
        node.classList.add(state);
    }
    stateEl.textContent = label;
}

function updateAgentsFromStages(stages) {
    (stages || []).forEach(s => {
        if (!ALL_AGENTS.includes(s.stage)) return;
        const ok = s.status === 'pass';
        const retryTag = s.retries > 0 ? ` · r${s.retries}` : '';
        const conf = typeof s.confidence === 'number' ? ` (${s.confidence.toFixed(2)})` : '';
        setAgentState(
            s.stage,
            ok ? 'pass' : 'fail',
            `${ok ? 'Pass' : 'Fail'}${retryTag}${conf}`
        );
    });
}

/* ── System & Store Status ────────────────────────────────────────────────── */
let storeReady = false;
let isIngesting = false;
let isAsking = false;

async function checkStoreStatus() {
    const dot = $('health-dot');
    const statusText = $('status-text');
    const storeTypeVal = $('store-type-val');
    const chunkCountVal = $('chunk-count-val');
    const banner = $('store-warning');

    try {
        const res = await fetch(`${API}/api/status`);
        if (!res.ok) throw new Error(`Status HTTP ${res.status}`);
        const data = await res.json();

        storeReady = Boolean(data.ready);
        if (dot) dot.className = 'status-dot online';
        if (statusText) statusText.textContent = 'Online';
        if (storeTypeVal) storeTypeVal.textContent = data.store_type || 'Unknown';
        if (chunkCountVal) {
            chunkCountVal.textContent = data.chunk_count >= 0 ? String(data.chunk_count) : 'N/A';
        }

        if (!storeReady) {
            banner.innerHTML =
                `<strong>Store is empty.</strong> Upload and process a document in ` +
                `<strong>Step 1 — Document Upload</strong> before running hybrid search. ` +
                `(${escapeHtml(data.store_type)}, chunks: ${escapeHtml(data.chunk_count)})`;
            banner.classList.remove('hidden');
        } else {
            banner.classList.add('hidden');
            // Allow jumping straight to Search if the backend already has chunks indexed
            unlockNav('panel-retrieve');
        }
    } catch (e) {
        storeReady = false;
        if (dot) dot.className = 'status-dot offline';
        if (statusText) statusText.textContent = 'Offline';
        if (storeTypeVal) storeTypeVal.textContent = '—';
        if (chunkCountVal) chunkCountVal.textContent = '—';
    }
}

checkStoreStatus();
setInterval(checkStoreStatus, 10000);

/* ── Panel / Tab Navigation ───────────────────────────────────────────────── */
const navItems = document.querySelectorAll('.nav-item');
const panels = document.querySelectorAll('.panel');
const pageTitle = $('page-title');

function showPanel(id) {
    panels.forEach(p => p.classList.remove('active'));
    navItems.forEach(n => {
        const active = n.dataset.panel === id;
        n.classList.toggle('active', active);
        n.setAttribute('aria-selected', active ? 'true' : 'false');
    });
    const panel = $(id);
    if (panel) panel.classList.add('active');
    const nav = document.querySelector(`[data-panel="${id}"]`);
    if (nav && pageTitle) {
        pageTitle.textContent = nav.querySelector('span:last-child').textContent;
    }
}

navItems.forEach(n => {
    n.addEventListener('click', () => {
        if (!n.classList.contains('locked')) showPanel(n.dataset.panel);
    });
});

document.addEventListener('click', e => {
    const btn = e.target.closest('[data-nav]');
    if (btn) showPanel(btn.dataset.nav);
});

function unlockNav(panelId) {
    const nav = document.querySelector(`[data-panel="${panelId}"]`);
    if (nav) {
        nav.classList.remove('locked');
        nav.removeAttribute('aria-disabled');
    }
}

/* ── File Upload ──────────────────────────────────────────────────────────── */
const dropZone = $('drop-zone');
const fileInput = $('file-input');
const previewArea = $('file-preview-area');
const docTextarea = $('doc-textarea');
const btnIngest = $('btn-ingest');
const btnClearFile = $('btn-clear-file');

let uploadedFile = null;

dropZone.addEventListener('click', () => fileInput.click());
dropZone.addEventListener('keydown', e => {
    if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        fileInput.click();
    }
});

['dragover', 'dragenter'].forEach(ev => {
    dropZone.addEventListener(ev, e => {
        e.preventDefault();
        dropZone.classList.add('over');
    });
});
['dragleave', 'dragend', 'drop'].forEach(ev => {
    dropZone.addEventListener(ev, e => {
        e.preventDefault();
        dropZone.classList.remove('over');
    });
});
dropZone.addEventListener('drop', e => {
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
        loadFile(e.dataTransfer.files[0]);
    }
});
fileInput.addEventListener('change', e => {
    if (e.target.files && e.target.files[0]) {
        loadFile(e.target.files[0]);
    }
});

btnClearFile?.addEventListener('click', () => {
    uploadedFile = null;
    fileInput.value = '';
    previewArea.classList.add('hidden');
    dropZone.style.display = 'flex';
    docTextarea.value = '';
    btnIngest.disabled = true;
    clearInlineError('upload-inline-error');
});

function loadFile(file) {
    clearInlineError('upload-inline-error');
    clearError();

    if (!/\.(md|txt|markdown|pdf)$/i.test(file.name)) {
        showInlineError('upload-inline-error', 'Unsupported file format. Please upload a .md, .txt, or .pdf document.');
        fileInput.value = '';
        return;
    }

    uploadedFile = file;
    const ext = (file.name.split('.').pop() || 'FILE').toUpperCase();
    $('preview-ext').textContent = ext;
    $('preview-name').textContent = file.name;
    $('preview-size').textContent = `${(file.size / 1024).toFixed(1)} KB`;
    dropZone.style.display = 'none';
    previewArea.classList.remove('hidden');
    btnIngest.disabled = false;

    if (/\.pdf$/i.test(file.name)) {
        docTextarea.value =
            `[PDF binary — "${file.name}" (${(file.size / 1024).toFixed(1)} KB)]\n\n` +
            `This PDF will be sent to the backend where PyMuPDF extracts text spans and infers headings by font size.`;
        docTextarea.readOnly = true;
    } else {
        docTextarea.readOnly = false;
        const reader = new FileReader();
        reader.onload = e => { docTextarea.value = e.target.result; };
        reader.onerror = () => {
            showInlineError('upload-inline-error', 'Could not read the selected file preview.');
        };
        reader.readAsText(file);
    }
}

/* ── Stage 1 → 3: Ingest ──────────────────────────────────────────────────── */
const pipelineBadge = $('pipeline-badge');

btnIngest.addEventListener('click', async () => {
    if (!uploadedFile || isIngesting) return;

    isIngesting = true;
    clearError();
    clearInlineError('upload-inline-error');

    btnIngest.disabled = true;
    $('btn-ingest-label').textContent = 'Processing…';
    $('btn-ingest-spinner').classList.remove('hidden');
    setBadge(pipelineBadge, 'running', 'INGESTING');

    setAgentState('ingestion', 'running', 'Running…');
    setAgentState('chunking', 'running', 'Queued');
    setAgentState('chunk_validation', 'running', 'Queued');
    setAgentState('retrieval', 'idle', 'Idle');
    setAgentState('retrieval_validation', 'idle', 'Idle');
    setAgentState('answer_generation', 'idle', 'Idle');

    try {
        const form = new FormData();
        form.append('file', uploadedFile);

        const res = await fetch(`${API}/api/ingest`, { method: 'POST', body: form });
        let data;
        try {
            data = await res.json();
        } catch {
            throw new Error(`Server returned an unexpected response (HTTP ${res.status}).`);
        }

        if (!res.ok) {
            throw new Error(data.detail || `Ingestion failed (HTTP ${res.status}).`);
        }

        updateAgentsFromStages(data.stages);
        renderIngestPanel(data, uploadedFile.name);
        renderChunkPanel(data);

        await checkStoreStatus();

        const isOk = data.final_status === 'success';
        setBadge(pipelineBadge, isOk ? 'pass' : 'fail', isOk ? 'INDEXED' : 'FAILED');
        unlockNav('panel-ingest');
        unlockNav('panel-chunk');
        if (isOk) unlockNav('panel-retrieve');
        showPanel('panel-ingest');
    } catch (err) {
        setBadge(pipelineBadge, 'fail', 'ERROR');
        setAgentState('ingestion', 'fail', 'Error');
        showInlineError('upload-inline-error', `Ingestion failed: ${err.message}`);
        showError(`Could not process "${uploadedFile.name}": ${err.message}`);
    } finally {
        isIngesting = false;
        btnIngest.disabled = !uploadedFile;
        $('btn-ingest-label').textContent = 'Process Document';
        $('btn-ingest-spinner').classList.add('hidden');
    }
});

/* ── Render: Ingest Panel ─────────────────────────────────────────────────── */
function renderIngestPanel(data, fileName) {
    const status = data.final_status === 'success' ? 'pass' : 'fail';
    const ingestStage = (data.stages || []).find(s => s.stage === 'ingestion') || {};
    const banner = $('stage-ingest-summary');
    banner.className = `stage-result ${status}`;
    banner.textContent =
        `Agent 1 (Ingestion): ${status.toUpperCase()} · ` +
        `Confidence: ${ingestStage.confidence ?? '—'} · ` +
        `${data.escalation_reason || 'Document processed.'}`;

    const docField = data.result?.document;
    const docId = typeof docField === 'string'
        ? docField
        : (docField?.doc_id || '—');

    $('meta-task-id').textContent = data.task_id || '—';
    $('meta-doc-id').textContent = docId;
    $('meta-file-name').textContent = fileName || '—';
    $('meta-ingest-conf').textContent =
        typeof ingestStage.confidence === 'number'
            ? ingestStage.confidence.toFixed(2)
            : '—';

    if (docField && typeof docField === 'object' && Array.isArray(docField.outline)) {
        $('outline-json').textContent = fmt(docField.outline);
    } else {
        $('outline-json').textContent =
            'The backend indexed the document outline inside the active vector store ' +
            'and returned a summary payload.\n\n' +
            fmt({
                document_id: docId,
                chunks_stored: data.result?.chunks_stored ?? 0,
                chunks_quarantined: data.result?.chunks_quarantined ?? 0,
                note: 'Run a query in Step 4 to see the section_path hierarchy surfaced by the Vectorless path.',
            });
    }

    const contractObj = { ...(data.result || {}) };
    if (contractObj.document && typeof contractObj.document === 'object') {
        const cleanDoc = { ...contractObj.document };
        delete cleanDoc.block_tree;
        contractObj.document = cleanDoc;
    }
    $('doc-contract-json').textContent = fmt(contractObj);
}

/* ── Render: Chunk Panel ──────────────────────────────────────────────────── */
function renderChunkPanel(data) {
    const stages = data.stages || [];
    const chunkStage = stages.find(s => s.stage === 'chunk_validation') || {};
    const valStatus = chunkStage.status === 'pass' ? 'pass' : 'fail';
    const chunksStored = data.result?.chunks_stored ?? 0;
    const chunksQuarantined = data.result?.chunks_quarantined ?? 0;

    const banner = $('stage-chunk-summary');
    banner.className = `stage-result ${valStatus}`;
    banner.textContent =
        `Agent 3 (Chunk Validator): ${valStatus.toUpperCase()} · ` +
        `Confidence: ${chunkStage.confidence ?? '—'} · ` +
        `Stored: ${chunksStored} · Quarantined: ${chunksQuarantined}`;

    $('metric-stored').textContent = String(chunksStored);
    $('metric-quarantined').textContent = String(chunksQuarantined);
    $('metric-val-conf').textContent =
        typeof chunkStage.confidence === 'number'
            ? chunkStage.confidence.toFixed(2)
            : '—';
    $('metric-val-retries').textContent = String(chunkStage.retries ?? 0);

    const chunkStages = stages.filter(s => s.stage === 'chunking' || s.stage === 'chunk_validation');
    $('chunk-val-json').textContent = fmt(chunkStages);

    const chunkList = $('chunk-list');
    if (chunksStored === 0) {
        chunkList.innerHTML = '<p class="empty-state">No chunks were stored for this document.</p>';
        return;
    }

    const docField = data.result?.document;
    const prefix = typeof docField === 'string' && docField ? docField : 'chunk';
    chunkList.innerHTML = '';
    for (let i = 1; i <= chunksStored; i++) {
        const card = document.createElement('div');
        card.className = 'chunk-card';
        card.innerHTML =
            `<div class="chunk-card-id">${escapeHtml(prefix)}-c${String(i).padStart(3, '0')}</div>` +
            `<div class="chunk-card-meta">` +
            `<span class="meta-pill meta-pill-ok">validated</span>` +
            `<span class="meta-pill">embedded</span>` +
            `</div>`;
        chunkList.appendChild(card);
    }
}

/* ── Stage 4 → 6: Hybrid Search ───────────────────────────────────────────── */
const askForm = $('ask-form');
const btnAsk = $('btn-ask');
const queryInput = $('query-input');

askForm?.addEventListener('submit', async e => {
    e.preventDefault();
    if (isAsking) return;

    clearError();
    clearInlineError('ask-inline-error');

    const query = queryInput.value.trim();
    if (!query) {
        showInlineError('ask-inline-error', 'Please enter a question before running the pipeline.');
        queryInput.focus();
        return;
    }

    await checkStoreStatus();
    if (!storeReady) {
        showInlineError('ask-inline-error', 'No document is indexed yet. Upload and process a document in Step 1 first.');
        showPanel('panel-upload');
        return;
    }

    isAsking = true;
    btnAsk.disabled = true;
    queryInput.disabled = true;
    $('btn-ask-label').textContent = 'Searching…';
    $('btn-ask-spinner').classList.remove('hidden');

    setBadge(pipelineBadge, 'running', 'RETRIEVING');
    setBadge($('val2-badge'), 'running', 'RUNNING');
    setAgentState('retrieval', 'running', 'Running…');
    setAgentState('retrieval_validation', 'running', 'Queued');
    setAgentState('answer_generation', 'running', 'Queued');

    $('final-answer').textContent = 'Running hybrid retrieval and validation gates…';
    $('final-answer').className = 'answer-body dim';
    $('citations-area').classList.add('hidden');
    $('unanswered-area').classList.add('hidden');
    $('vector-cards').innerHTML = '<p class="empty-state">Running dense vector search…</p>';
    $('struct-cards').innerHTML = '<p class="empty-state">Running vectorless outline traversal…</p>';
    $('vector-results').textContent = 'Running dense vector search…';
    $('struct-results').textContent = 'Running vectorless outline traversal…';

    try {
        const form = new FormData();
        form.append('query', query);

        const res = await fetch(`${API}/api/ask`, { method: 'POST', body: form });
        let data;
        try {
            data = await res.json();
        } catch {
            throw new Error(`Server returned an unexpected response (HTTP ${res.status}).`);
        }

        if (!res.ok) {
            throw new Error(data.detail || `Query failed (HTTP ${res.status}).`);
        }

        updateAgentsFromStages(data.stages);
        renderRetrievePanel(data);

        const isOk = data.final_status === 'success';
        setBadge(pipelineBadge, isOk ? 'pass' : 'fail', isOk ? 'DONE' : 'REFUSED');
    } catch (err) {
        // Preserve entered query text on failure
        setBadge(pipelineBadge, 'fail', 'ERROR');
        setBadge($('val2-badge'), 'fail', 'ERROR');
        setAgentState('retrieval', 'fail', 'Error');
        $('final-answer').textContent = `Could not complete the request: ${err.message}`;
        $('final-answer').className = 'answer-body';
        showInlineError('ask-inline-error', `Request failed: ${err.message}`);
    } finally {
        isAsking = false;
        btnAsk.disabled = false;
        queryInput.disabled = false;
        $('btn-ask-label').textContent = 'Ask Pipeline';
        $('btn-ask-spinner').classList.add('hidden');
    }
});

/* ── Render: Retrieve Panel ───────────────────────────────────────────────── */
function renderRetrievalCards(containerId, chunks, emptyMsg) {
    const el = $(containerId);
    if (!el) return;
    if (!chunks.length) {
        el.innerHTML = `<p class="empty-state">${escapeHtml(emptyMsg)}</p>`;
        return;
    }
    el.innerHTML = chunks.map(c => {
        const score = typeof c.relevance_score === 'number' ? c.relevance_score : 0;
        const pct = Math.max(0, Math.min(100, Math.round(score * 100)));
        const tagClass =
            c.source_path === 'both' ? 'tag-both' :
            c.source_path === 'vectorless' ? 'tag-violet' : 'tag-cyan';
        return `
            <article class="ret-card">
                <div class="ret-top">
                    <span class="ret-id">${escapeHtml(c.chunk_id)}</span>
                    <span class="tag ${tagClass}">${escapeHtml(c.source_path)}</span>
                </div>
                <div class="ret-path">${escapeHtml(c.section_path || 'Document root')}</div>
                <div class="ret-bar" title="Relevance score: ${score.toFixed(3)}">
                    <div class="ret-bar-fill" style="width:${pct}%"></div>
                </div>
                <p class="ret-text">${escapeHtml(c.text || '')}</p>
                <div class="ret-score">Score: ${score.toFixed(3)}</div>
            </article>
        `;
    }).join('');
}

function renderRetrievePanel(data) {
    const stages = data.stages || [];
    const valStage = stages.find(s => s.stage === 'retrieval_validation') || {};

    const retrieved = data.result?.retrieval?.retrieved_chunks ?? [];
    const vChunks = retrieved.filter(c => c.source_path === 'vector' || c.source_path === 'both');
    const sChunks = retrieved.filter(c => c.source_path === 'vectorless' || c.source_path === 'both');

    $('vector-count').textContent = `${vChunks.length} ${vChunks.length === 1 ? 'hit' : 'hits'}`;
    $('struct-count').textContent = `${sChunks.length} ${sChunks.length === 1 ? 'hit' : 'hits'}`;

    renderRetrievalCards('vector-cards', vChunks, 'No vector matches returned.');
    renderRetrievalCards('struct-cards', sChunks, 'No vectorless outline matches returned.');

    $('vector-results').textContent = vChunks.length ? fmt(vChunks) : 'No vector matches returned.';
    $('struct-results').textContent = sChunks.length ? fmt(sChunks) : 'No vectorless matches returned.';

    const citationsArea = $('citations-area');
    const unansweredArea = $('unanswered-area');
    const unansweredList = $('unanswered-list');
    citationsArea.classList.add('hidden');
    unansweredArea.classList.add('hidden');

    if (data.final_status === 'success' && data.result?.answer) {
        const conf = typeof valStage.confidence === 'number' ? valStage.confidence.toFixed(2) : '?';
        setBadge($('val2-badge'), 'pass', `PASS · CONF ${conf}`);

        const ans = data.result.answer;
        $('final-answer').textContent = ans.answer || 'No answer text returned.';
        $('final-answer').className = 'answer-body';

        if (Array.isArray(ans.unanswered_parts) && ans.unanswered_parts.length) {
            unansweredList.innerHTML = ans.unanswered_parts
                .map(part => `<li>${escapeHtml(part)}</li>`)
                .join('');
            unansweredArea.classList.remove('hidden');
        }

        if (Array.isArray(ans.citations) && ans.citations.length) {
            citationsArea.innerHTML =
                '<div class="citations-hd">Citations &amp; Source References</div>' +
                ans.citations.map(c => `
                    <div class="cit-row">
                        <span class="cit-ids">${escapeHtml((c.chunk_ids || []).join(', ') || 'source')}</span>
                        <span class="cit-claim">${escapeHtml(c.claim || '')}</span>
                    </div>
                `).join('');
            citationsArea.classList.remove('hidden');
        }
    } else {
        const reason = data.escalation_reason || 'Insufficient context — query refused to prevent hallucination.';
        const isInsufficient = data.result?.error === 'insufficient_context';
        setBadge($('val2-badge'), 'fail', isInsufficient ? 'INSUFFICIENT CONTEXT' : 'FAILED');
        $('final-answer').textContent = isInsufficient
            ? 'The pipeline refused to answer because the retrieved context did not pass the sufficiency gate.'
            : reason;
        $('final-answer').className = 'answer-body';

        unansweredList.innerHTML = `<li>${escapeHtml(reason)}</li>`;
        unansweredArea.classList.remove('hidden');
    }
}
