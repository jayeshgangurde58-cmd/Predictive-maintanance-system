/* chatbot-widget.js — Floating Side Chatbot Logo Button + Slide-Out Q&A Drawer */

import { askPredictionAssistant } from './api.js';
import { el, clear } from './util/dom.js';

function renderFormattedMessage(text) {
  const wrap = el('div', {});
  const paragraphs = String(text || '').split('\n');
  paragraphs.forEach((line) => {
    const p = el('div', { style: line.trim() === '' ? 'height: 7px;' : 'margin-bottom: 4px;' });
    const parts = line.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
    parts.forEach((part) => {
      if (part.startsWith('**') && part.endsWith('**')) {
        p.appendChild(el('strong', {}, part.slice(2, -2)));
      } else if (part.startsWith('`') && part.endsWith('`')) {
        p.appendChild(el('code', {
          style: 'background: rgba(15,23,42,0.07); padding: 1px 5px; border-radius: 4px; font-family: var(--font-mono); font-size: 12px;'
        }, part.slice(1, -1)));
      } else {
        p.appendChild(document.createTextNode(part));
      }
    });
    wrap.appendChild(p);
  });
  return wrap;
}

function chatLogoSvg() {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('width', '22');
  svg.setAttribute('height', '22');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('fill', 'none');
  svg.setAttribute('stroke', 'currentColor');
  svg.setAttribute('stroke-width', '2');
  svg.setAttribute('stroke-linecap', 'round');
  svg.setAttribute('stroke-linejoin', 'round');
  svg.setAttribute('aria-hidden', 'true');
  svg.innerHTML =
    '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>' +
    '<circle cx="9" cy="10" r="1" fill="currentColor"></circle>' +
    '<circle cx="12" cy="10" r="1" fill="currentColor"></circle>' +
    '<circle cx="15" cy="10" r="1" fill="currentColor"></circle>';
  return svg;
}

export function mountFloatingChatbot({ machineId = '', machineName = 'SENTINEL PdM', prediction = null, fleetSummary = null } = {}) {
  // Remove any stale floating widget instance if user runs a new prediction
  const prevFab = document.getElementById('sentinel-chatbot-fab');
  const prevDrawer = document.getElementById('sentinel-chatbot-drawer');
  if (prevFab) prevFab.remove();
  if (prevDrawer) prevDrawer.remove();

  const hasPred = Boolean(prediction && (prediction.sensor_analysis || prediction.risk_score != null));
  const predObj = hasPred ? prediction : {};
  const riskGuides = predObj.parameter_risk_guidance || [];
  const messagesWrap = el('div', { class: 'chat-messages', id: 'chat-messages' });

  const addMessage = (role, content) => {
    const msg = el('div', { class: `chat-msg chat-msg--${role}` });
    if (role === 'bot') {
      msg.appendChild(renderFormattedMessage(content));
    } else {
      msg.textContent = content;
    }
    messagesWrap.appendChild(msg);
    messagesWrap.scrollTop = messagesWrap.scrollHeight;
    return msg;
  };

  let welcome;
  let quickQuestions;
  let placeholderText;
  let subtitleText;

  if (hasPred) {
    const rScore = predObj.risk_score ?? 0;
    const rLevel = (predObj.risk_level || 'low').toUpperCase();
    const rRul = predObj.rul?.remaining_display || 'N/A';
    welcome = riskGuides.length > 0
      ? `**${machineName}** — Risk **${rScore}/100 (${rLevel})** | RUL **${rRul}**.\n**${riskGuides.length} risky parameter(s)** flagged (${riskGuides.map((g) => g.label).join(', ')}).\n\nAsk any question — *"What if vibration rises to 7?"*, *"Why is risk high?"*, *"How to overcome?"*, or about SENTINEL's ML/datasets.`
      : `**${machineName}** — Healthy baseline (**${rScore}/100 ${rLevel}**, RUL **${rRul}**).\n\nAsk about any sensor margin, TreeSHAP score, OEM specs, datasets, or run a live *"What if..."* scenario.`;
    quickQuestions = [
      'Which parameters are risky and why?',
      'How do I overcome these risks?',
      'Is it safe to keep running?',
      'Why are TreeSHAP values negative?',
      'Compare all parameters and margins'
    ];
    placeholderText = 'Ask about risks, RUL, specs, or "What if vibration reaches 6.5?"...';
    subtitleText = `${machineName} · Grounded Q&A & Live Simulation`;
  } else if (fleetSummary && fleetSummary.summary) {
    const fs = fleetSummary.summary;
    welcome = `**Bulk Fleet Analysis Assistant (${fleetSummary.datasetName || 'CSV'})**\n**${fs.analysed || 0} rows** scored (**${fs.critical || 0}** critical, **${fs.high || 0}** high, **${fs.unknownMachineCount || 0}** unknown machines).\n\nAsk me to summarize critical fleet assets, explain unknown/OOD flags, MetroPT-3 mapping, or ML models.`;
    quickQuestions = [
      'Summarize my fleet analysis results',
      'How are unknown machines and OOD data handled?',
      'What datasets and ML algorithms power SENTINEL?',
      'Compare XGBoost, Random Forest, and HistGradientBoosting'
    ];
    placeholderText = 'Ask about fleet results, CSV schemas, or ML benchmarks...';
    subtitleText = `Fleet Analysis · ${fleetSummary.datasetName || 'Dataset'} Q&A`;
  } else {
    welcome = `**${machineName} Assistant Ready**\nAsk me anything about **SENTINEL PdM**:\n- **Datasets & ML Models:** MetroPT-3, AI4I 2020, Kaggle/Mendeley, PR-AUC/R² metrics & TreeSHAP\n- **40 OEM Models (8 families):** Specs, faults, parameters & maintenance\n- **Bulk CSV & Unknown Machine Data:** Schema auto-detection & OOD alerts`;
    quickQuestions = [
      'What datasets and ML algorithms power SENTINEL PdM?',
      'Show all 8 supported machine families',
      'How are unknown machines and OOD data handled?',
      'How does bulk CSV fleet analysis work?'
    ];
    placeholderText = 'Ask about any machine, dataset, ML model, or project feature...';
    subtitleText = `${machineName} · Project, Catalog & ML Knowledge`;
  }

  addMessage('bot', welcome);

  const chipsWrap = el('div', { class: 'chat-panel__chips' });
  const input = el('input', {
    type: 'text',
    class: 'input',
    placeholder: placeholderText
  });
  const sendBtn = el('button', { type: 'submit', class: 'btn btn--primary btn--sm' }, 'Send');

  const submitQuestion = async (qText) => {
    const q = qText.trim();
    if (!q) return;
    addMessage('user', q);
    input.value = '';
    input.disabled = true;
    sendBtn.disabled = true;
    const typingEl = addMessage('bot', 'Searching telemetry, ML benchmarks & OEM knowledge...');
    try {
      const reply = await askPredictionAssistant(machineId, q, hasPred ? predObj : null, fleetSummary);
      typingEl.remove();
      addMessage('bot', reply.answer || 'No response available.');
    } catch (err) {
      typingEl.remove();
      addMessage('bot', `Unable to reach assistant: ${err.message}`);
    } finally {
      input.disabled = false;
      sendBtn.disabled = false;
      input.focus();
    }
  };

  quickQuestions.forEach((q) => {
    const chip = el('button', { type: 'button', class: 'chat-chip' }, q);
    chip.onclick = () => submitQuestion(q);
    chipsWrap.appendChild(chip);
  });

  const form = el('form', { class: 'chat-input-bar' }, [input, sendBtn]);
  form.onsubmit = (e) => {
    e.preventDefault();
    submitQuestion(input.value);
  };

  const closeBtn = el('button', {
    type: 'button',
    class: 'chatbot-close-btn',
    'aria-label': 'Close AI Assistant',
    title: 'Close'
  }, '×');

  const drawer = el('aside', {
    id: 'sentinel-chatbot-drawer',
    class: 'chatbot-drawer',
    role: 'dialog',
    'aria-label': 'SENTINEL AI Assistant'
  }, [
    el('div', { class: 'chat-panel__head' }, [
      el('div', {}, [
        el('h2', { class: 'chat-panel__title' }, 'SENTINEL AI Assistant'),
        el('div', { class: 'chat-panel__sub' }, subtitleText)
      ]),
      closeBtn
    ]),
    chipsWrap,
    messagesWrap,
    form
  ]);

  const fab = el('button', {
    id: 'sentinel-chatbot-fab',
    type: 'button',
    class: 'chatbot-fab',
    'aria-expanded': 'false',
    'aria-controls': 'sentinel-chatbot-drawer',
    title: 'Open SENTINEL Prediction Assistant'
  }, [
    chatLogoSvg(),
    el('span', {}, 'Ask AI'),
    el('span', { class: 'chatbot-fab__dot', 'aria-hidden': 'true' })
  ]);

  const setOpen = (open) => {
    drawer.classList.toggle('is-open', open);
    fab.setAttribute('aria-expanded', String(open));
    if (open) setTimeout(() => input.focus(), 60);
  };

  fab.addEventListener('click', () => setOpen(!drawer.classList.contains('is-open')));
  closeBtn.addEventListener('click', () => setOpen(false));
  document.addEventListener('keydown', (ev) => {
    if (ev.key === 'Escape' && drawer.classList.contains('is-open')) setOpen(false);
  });

  document.body.appendChild(drawer);
  document.body.appendChild(fab);
}
