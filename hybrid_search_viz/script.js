/**
 * Agentic RAG Swarm - Frontend Orchestrator Controller
 * Manages live document ingestion, JSON outline tree rendering,
 * chunk pool inspection, dual-path hybrid search, and quality gate metrics.
 */

// Application State
const state = {
  currentStage: 1,
  currentFile: null,
  rawContent: "",
  activeDoc: null,
  chunks: [],
  chunkValidation: null,
  storeStatus: { has_data: false, chunk_count: 0, current_document: null },
  sampleQueries: {
    pdf_guide: [
      "What is the 6-agent swarm architecture?",
      "How does the dual-path hybrid search work?",
      "What security standards and encryption are implemented?",
      "What is the problem with traditional naive RAG?"
    ],
    acme: [
      "What encryption standards does the platform use?",
      "What does section 4 say about pricing?",
      "How do the security controls compare to the data plane architecture?",
      "What are the planned roadmap features?"
    ],
    ml: [
      "What is supervised learning and what algorithms are covered?",
      "What topics are covered in the Machine Learning syllabus index?",
      "What is the vision of the department?",
      "What are the classification models and their types?"
    ],
    txt_spec: [
      "What storage engine and vector dimension are specified?",
      "How does swarm coordination handle retries?",
      "What cloud LLM endpoints are used for reasoning?"
    ]
  }
};

// DOM Elements
const elements = {
  dropZone: document.getElementById('drop-zone'),
  fileInput: document.getElementById('file-input'),
  docPreviewText: document.getElementById('doc-preview-text'),
  previewFilename: document.getElementById('preview-filename'),
  previewFileType: document.getElementById('preview-filetype'),
  btnProcessDoc: document.getElementById('btn-process-doc'),
  storeWarning: document.getElementById('store-warning'),
  activeDocName: document.getElementById('active-doc-name'),
  activeChunkCount: document.getElementById('active-chunk-count'),
  storeStatusText: document.getElementById('store-status-text'),
  btnResetStore: document.getElementById('btn-reset-store'),
  
  // Stage 2
  treeHierarchyView: document.getElementById('tree-hierarchy-view'),
  rawJsonViewer: document.getElementById('raw-json-viewer'),
  treeNodesCount: document.getElementById('tree-nodes-count'),
  treeBlocksCount: document.getElementById('tree-blocks-count'),

  // Stage 3
  chunkCardsGrid: document.getElementById('chunk-cards-grid'),
  chunkPoolBadge: document.getElementById('chunk-pool-badge'),
  chunkGateStatusIndicator: document.getElementById('chunk-gate-status-indicator'),
  chunkGateStatusLabel: document.getElementById('chunk-gate-status-label'),
  gateCoherenceScore: document.getElementById('gate-coherence-score'),
  gateBoundaryScore: document.getElementById('gate-boundary-score'),
  gatePassedChunks: document.getElementById('gate-passed-chunks'),

  // Stage 4
  queryInput: document.getElementById('query-input'),
  btnAsk: document.getElementById('btn-ask'),
  queryChipsList: document.getElementById('query-chips-list'),
  vectorMatchesList: document.getElementById('vector-matches-list'),
  vectorlessMatchesList: document.getElementById('vectorless-matches-list'),
  contextGateIndicator: document.getElementById('context-gate-indicator'),
  contextGateVerdict: document.getElementById('context-gate-verdict'),
  ctxSufficiency: document.getElementById('ctx-sufficiency'),
  ctxGroundedness: document.getElementById('ctx-groundedness'),
  ctxRelShare: document.getElementById('ctx-rel-share'),
  contextGateReason: document.getElementById('context-gate-reason'),
  answerText: document.getElementById('answer-text'),
  answerModelTag: document.getElementById('answer-model-tag'),
  answerExecTime: document.getElementById('answer-exec-time'),
  citationsList: document.getElementById('citations-list'),

  // Terminal
  terminalLogs: document.getElementById('terminal-logs')
};

// Initialize
document.addEventListener('DOMContentLoaded', () => {
  setupEventListeners();
  checkStoreStatus();
  // Auto-load Acme sample into preview by default
  loadSample('acme');
});

// Setup Event Listeners
function setupEventListeners() {
  // File Drop Zone
  const dropZone = elements.dropZone;
  ['dragenter', 'dragover'].forEach(eventName => {
    dropZone.addEventListener(eventName, (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropZone.classList.add('drag-over');
    });
  });

  ['dragleave', 'drop'].forEach(eventName => {
    dropZone.addEventListener(eventName, (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropZone.classList.remove('drag-over');
    });
  });

  dropZone.addEventListener('drop', (e) => {
    const files = e.dataTransfer.files;
    if (files.length > 0) {
      handleFileSelected(files[0]);
    }
  });

  elements.fileInput.addEventListener('change', (e) => {
    if (e.target.files.length > 0) {
      handleFileSelected(e.target.files[0]);
    }
  });

  elements.btnResetStore.addEventListener('click', resetStore);

  elements.queryInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      runSearch();
    }
  });
}

// Stage Navigation
function switchStage(stepNum) {
  state.currentStage = stepNum;
  
  // Update Stepper Tabs
  document.querySelectorAll('.step-tab').forEach(tab => {
    const tabStep = parseInt(tab.getAttribute('data-step'));
    tab.classList.toggle('active', tabStep === stepNum);
  });

  // Update Panels
  document.querySelectorAll('.stage-panel').forEach(panel => {
    panel.classList.remove('active');
  });
  const activePanel = document.getElementById(`stage-${stepNum}`);
  if (activePanel) {
    activePanel.classList.add('active');
  }
}

// Logging
function addLog(message, type = 'info') {
  const line = document.createElement('div');
  line.className = `log-line ${type}`;
  line.textContent = message;
  elements.terminalLogs.appendChild(line);
  elements.terminalLogs.scrollTop = elements.terminalLogs.scrollHeight;
}

function clearLogs() {
  elements.terminalLogs.innerHTML = '';
  addLog('[System] Terminal logs cleared.', 'info');
}

// Handle File Selection
function handleFileSelected(file) {
  state.currentFile = file;
  elements.previewFilename.textContent = file.name;
  const ext = file.name.split('.').pop().toLowerCase();
  elements.previewFileType.textContent = ext.toUpperCase();

  if (ext === 'pdf') {
    elements.docPreviewText.value = `[PDF Document Selected: ${file.name}]\n\nFile Size: ${(file.size / 1024).toFixed(1)} KB\n\nClick "Process Document & Run Swarm" to parse text, compute body font statistical clustering, build the Vectorless JSON Tree, and chunk hierarchically.`;
    elements.docPreviewText.disabled = true;
    addLog(`[System] PDF file loaded: ${file.name} (${(file.size / 1024).toFixed(1)} KB)`, 'info');
  } else {
    elements.docPreviewText.disabled = false;
    const reader = new FileReader();
    reader.onload = (e) => {
      state.rawContent = e.target.result;
      elements.docPreviewText.value = state.rawContent;
      addLog(`[System] Loaded ${file.name} (${state.rawContent.length} chars)`, 'info');
    };
    reader.readAsText(file);
  }
}

// Load Pre-built Sample
async function loadSample(sampleName) {
  try {
    addLog(`[System] Fetching sample document: ${sampleName}...`, 'info');
    const response = await fetch(`/api/sample-content?sample=${sampleName}`);
    if (!response.ok) throw new Error('Sample fetch failed');
    const data = await response.json();
    
    state.currentFile = null;
    state.rawContent = data.content;
    const ext = data.filename.split('.').pop().toUpperCase();
    elements.previewFilename.textContent = data.filename;
    elements.previewFileType.textContent = ext;

    if (data.is_binary && data.ingest_result) {
      elements.docPreviewText.disabled = true;
      elements.docPreviewText.value = data.content;
      renderPipelineResults(data.ingest_result);
      addLog(`[System] PDF Sample '${data.filename}' ingested successfully (${data.ingest_result.chunks.length} chunks generated).`, 'success');
    } else {
      elements.docPreviewText.disabled = false;
      elements.docPreviewText.value = data.content;
      addLog(`[System] Sample '${data.filename}' ready for processing.`, 'success');
    }

    // Update Sample Query Chips
    updateQueryChips(sampleName);
  } catch (err) {
    addLog(`[System] Error loading sample: ${err.message}`, 'error');
  }
}

function updateQueryChips(sampleKey) {
  const queries = state.sampleQueries[sampleKey] || state.sampleQueries.acme;
  elements.queryChipsList.innerHTML = queries.map(q => 
    `<button class="chip" onclick="setQuery(this.innerText)">${q}</button>`
  ).join('');
}

function setQuery(text) {
  elements.queryInput.value = text;
}

// Process Document (Stage 1 -> Run Swarm)
async function processDocument() {
  const btn = elements.btnProcessDoc;
  btn.disabled = true;
  btn.innerHTML = `<span class="logo-pulse"></span> Processing Swarm...`;

  addLog('==================================================', 'info');
  addLog('[Orchestrator] Starting Document Ingestion Pipeline...', 'info');

  try {
    let response;
    if (state.currentFile) {
      const formData = new FormData();
      formData.append('file', state.currentFile);
      response = await fetch('/api/ingest', { method: 'POST', body: formData });
    } else {
      const textContent = elements.docPreviewText.value;
      const filename = elements.previewFilename.textContent || 'document.md';
      response = await fetch('/api/ingest', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ content: textContent, filename: filename })
      });
    }

    const data = await response.json();
    if (!response.ok || data.status === 'error') {
      throw new Error(data.message || 'Ingestion failed');
    }

    // Output server logs to terminal
    if (data.logs) {
      data.logs.forEach(l => addLog(l, 'info'));
    }

    state.activeDoc = data.document;
    state.chunks = data.chunks || [];
    state.chunkValidation = data.chunk_validation;

    // Render Stage 2: JSON Tree
    renderOutlineTree(data.document);

    // Render Stage 3: Chunks & Gate
    renderChunkPool(data.chunks, data.chunk_validation);

    // Update Header Badges
    await checkStoreStatus();

    addLog(`[Orchestrator] Ingestion Complete in ${data.execution_time_ms} ms!`, 'success');

    // Automatically transition to Stage 2
    setTimeout(() => {
      switchStage(2);
    }, 400);

  } catch (err) {
    addLog(`[Orchestrator] ERROR: ${err.message}`, 'error');
    alert(`Ingestion Error: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.innerHTML = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="5 3 19 12 5 21 5 3"/></svg><span>Process Document & Run Swarm</span>`;
  }
}

// Render Stage 2: Outline Tree & JSON Viewer
function renderOutlineTree(doc) {
  if (!doc) return;

  elements.treeNodesCount.textContent = `Headings: ${doc.outline ? doc.outline.length : 0}`;
  elements.treeBlocksCount.textContent = `Blocks: ${doc.blocks ? doc.blocks.length : 0}`;

  // Visual Hierarchy List
  if (doc.outline && doc.outline.length > 0) {
    elements.treeHierarchyView.innerHTML = doc.outline.map(node => {
      const indent = (node.level - 1) * 20;
      return `
        <div class="tree-node-item" style="margin-left: ${indent}px;">
          <span class="level-badge level-h${node.level}">H${node.level}</span>
          <span class="node-heading-text">${node.heading}</span>
          <span class="node-offset">[${node.start_offset}:${node.end_offset}]</span>
        </div>
      `;
    }).join('');
  } else {
    elements.treeHierarchyView.innerHTML = `<div class="empty-state">No outline nodes detected.</div>`;
  }

  // Raw JSON Schema
  elements.rawJsonViewer.textContent = JSON.stringify(doc, null, 2);
}

function copyJsonTree() {
  const jsonText = elements.rawJsonViewer.textContent;
  navigator.clipboard.writeText(jsonText).then(() => {
    addLog('[System] Document contract JSON copied to clipboard.', 'info');
  });
}

// Render Stage 3: Chunks & Quality Gate
function renderChunkPool(chunks, gateResult) {
  // Quality Gate Card
  if (gateResult) {
    elements.gateCoherenceScore.textContent = gateResult.coherence_score.toFixed(2);
    elements.gateBoundaryScore.textContent = gateResult.boundary_quality.toFixed(2);
    elements.gatePassedChunks.textContent = `${gateResult.passed_chunks} / ${gateResult.total_chunks}`;
    elements.chunkGateStatusLabel.textContent = gateResult.status.toUpperCase();
    
    elements.chunkGateStatusIndicator.className = `gate-status-indicator ${gateResult.status}`;
  }

  // Chunk Grid
  elements.chunkPoolBadge.textContent = `${chunks.length} Chunks`;
  if (chunks && chunks.length > 0) {
    elements.chunkCardsGrid.innerHTML = chunks.map(c => `
      <div class="chunk-card">
        <div class="chunk-header">
          <span class="chunk-id">${c.chunk_id}</span>
          <span class="chunk-tokens">${c.token_count} tokens</span>
        </div>
        <div class="chunk-path">${c.section_path}</div>
        <div class="chunk-text">${escapeHtml(c.text)}</div>
      </div>
    `).join('');
  } else {
    elements.chunkCardsGrid.innerHTML = `<div class="empty-state">No chunks available.</div>`;
  }
}

// Run Stage 4: Dual-Path Hybrid Search & Synthesis
async function runSearch() {
  const query = elements.queryInput.value.trim();
  if (!query) {
    alert('Please enter a query to search.');
    return;
  }

  if (!state.storeStatus.has_data) {
    elements.storeWarning.classList.remove('hidden');
    switchStage(1);
    addLog('[Orchestrator] Store is empty. Please process a document first.', 'warning');
    return;
  }

  const btn = elements.btnAsk;
  btn.disabled = true;
  btn.innerHTML = `<span class="logo-pulse"></span> Searching Swarm...`;

  addLog('--------------------------------------------------', 'info');
  addLog(`[Orchestrator] Running Hybrid Query: "${query}"`, 'info');

  try {
    const response = await fetch('/api/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query: query })
    });

    const data = await response.json();
    if (!response.ok || data.status === 'error') {
      throw new Error(data.message || 'Search execution failed');
    }

    if (data.logs) {
      data.logs.forEach(l => addLog(l, 'info'));
    }

    const ret = data.retrieval;
    const val = data.retrieval_validation;
    const ans = data.answer;

    // 1. Vector Path Matches
    if (ret && ret.vector_matches && ret.vector_matches.length > 0) {
      elements.vectorMatchesList.innerHTML = ret.vector_matches.map(m => `
        <div class="match-item">
          <div class="match-header">
            <span class="match-cid">${m.chunk_id}</span>
            <span class="match-score">Score: ${m.score.toFixed(3)}</span>
          </div>
          <div class="match-path">${m.section_path}</div>
          <div class="match-text">${escapeHtml(m.text.substring(0, 140))}...</div>
        </div>
      `).join('');
    } else {
      elements.vectorMatchesList.innerHTML = `<div class="empty-state">No dense vector matches returned.</div>`;
    }

    // 2. Vectorless Path Matches
    if (ret && ret.vectorless_matches && ret.vectorless_matches.length > 0) {
      elements.vectorlessMatchesList.innerHTML = ret.vectorless_matches.map(m => `
        <div class="match-item">
          <div class="match-header">
            <span class="match-cid">${m.chunk_id}</span>
            <span class="match-score">Rank ${m.rank}</span>
          </div>
          <div class="match-path">${m.section_path}</div>
          <div class="match-text">${escapeHtml(m.text.substring(0, 140))}...</div>
        </div>
      `).join('');
    } else {
      elements.vectorlessMatchesList.innerHTML = `<div class="empty-state">No vectorless outline matches returned.</div>`;
    }

    // 3. Context Validation Gate
    if (val) {
      elements.contextGateVerdict.textContent = val.status.toUpperCase();
      elements.contextGateIndicator.className = `gate-status-indicator ${val.status}`;
      elements.ctxSufficiency.textContent = val.sufficiency.toFixed(2);
      elements.ctxGroundedness.textContent = val.groundedness_risk.toFixed(2);
      elements.ctxRelShare.textContent = val.relevant_share.toFixed(2);
      elements.contextGateReason.textContent = val.reason;
    }

    // 4. Synthesized Answer & Citations
    if (ans) {
      elements.answerText.textContent = ans.answer;
      elements.answerModelTag.textContent = ans.model_used || 'Heuristic Synthesis';
      elements.answerExecTime.textContent = `${data.execution_time_ms} ms`;

      if (ans.citations && ans.citations.length > 0) {
        elements.citationsList.innerHTML = ans.citations.map(c => `
          <div class="citation-chip">
            <div class="citation-meta">
              <span>[${c.citation_id}] Chunk: ${c.chunk_id}</span>
              <span>${c.section_path}</span>
            </div>
            <div class="citation-snippet">"${escapeHtml(c.snippet)}"</div>
          </div>
        `).join('');
      } else {
        elements.citationsList.innerHTML = `<div class="empty-state">No citations attached.</div>`;
      }
    }

    addLog(`[Orchestrator] Query synthesis completed in ${data.execution_time_ms} ms.`, 'success');

  } catch (err) {
    addLog(`[Orchestrator] Query Error: ${err.message}`, 'error');
    alert(`Query Error: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.innerHTML = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg><span>Run Hybrid Search</span>`;
  }
}

// Check Store Status from Backend API
async function checkStoreStatus() {
  try {
    const res = await fetch('/api/status');
    const data = await res.json();
    state.storeStatus = data;

    elements.activeChunkCount.textContent = data.chunk_count || 0;
    elements.activeDocName.textContent = data.current_document || 'None';

    if (data.has_data) {
      elements.storeWarning.classList.add('hidden');
      elements.storeStatusText.textContent = `Store: Ready (${data.chunk_count} chunks)`;
    } else {
      elements.storeStatusText.textContent = 'Store: Empty';
    }
  } catch (err) {
    elements.storeStatusText.textContent = 'Store: Offline';
  }
}

// Reset Store
async function resetStore() {
  if (!confirm('Are you sure you want to reset the store and clear all ingested data?')) {
    return;
  }
  try {
    await fetch('/api/reset', { method: 'POST' });
    addLog('[Orchestrator] Vector store and outline indices cleared.', 'warning');
    state.activeDoc = null;
    state.chunks = [];
    state.chunkValidation = null;

    elements.treeHierarchyView.innerHTML = `<div class="empty-state">No document outline loaded. Process a document in Stage 1.</div>`;
    elements.rawJsonViewer.textContent = '// Document JSON schema will appear here after ingestion...';
    elements.chunkCardsGrid.innerHTML = `<div class="empty-state">No chunks generated yet. Ingest a document in Stage 1.</div>`;
    elements.vectorMatchesList.innerHTML = `<div class="empty-state">Execute a query above to see dense vector matches.</div>`;
    elements.vectorlessMatchesList.innerHTML = `<div class="empty-state">Execute a query above to see vectorless outline matches.</div>`;
    elements.answerText.textContent = 'Synthesized response will appear here after search execution.';
    elements.citationsList.innerHTML = '';

    await checkStoreStatus();
    switchStage(1);
  } catch (err) {
    addLog(`[System] Reset failed: ${err.message}`, 'error');
  }
}

// Helper: Escape HTML
function escapeHtml(text) {
  if (!text) return '';
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}
