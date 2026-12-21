// The page. The extension posts one message, the reader's result or an
// error, and the page lays it out: identity, then image, then the tabs.
import { element } from './dom.js';
import { buildFiles } from './files.js';
import { buildImage } from './image.js';
import { buildPanels } from './panels.js';

const app = document.getElementById('app');

window.addEventListener('message', (event) => {
  const message = event.data;
  if (message.type === 'error') {
    showError(message.message);
  } else if (message.type === 'data') {
    render(message.payload);
  }
});

function render(result) {
  if (!result || result.ok === false) {
    const lines = [(result && result.error) || 'The bridge returned no data.'];
    if (result && result.hint) {
      lines.push('', result.hint);
    }
    showError(lines.join('\n'));
    return;
  }

  app.textContent = '';
  app.appendChild(buildHeader(result));
  app.appendChild(buildImage(result.images) || buildNoImageNote(result));
  const panels = buildPanels(result);
  if (panels) {
    app.appendChild(panels);
  }
}

/** File name and standard, then a box with what the product is and its files. */
function buildHeader(result) {
  const header = document.createElement('header');
  const fileName = baseName(result.file) || 'product';
  const summary = result.summary || {};

  const title = element('div', 'title');
  title.appendChild(element('h1', 'filename', fileName));
  if (summary.standard && summary.standard !== 'unknown') {
    title.appendChild(element('span', 'badge', summary.standard));
  }
  header.appendChild(title);

  const facts = element('div', 'facts');
  for (const [key, field] of Object.entries(summary)) {
    if (key === 'standard' || !field || !field.value) {
      continue;
    }
    if (key === 'product_id' && isSameName(field.value, fileName)) {
      continue; // the title already says it
    }
    facts.appendChild(buildFact(field.label, field.value));
  }
  const files = buildFiles(result.files, result.reader, summary.standard);
  const box = element('div', 'product');
  if (facts.childElementCount > 0) {
    box.appendChild(facts);
  }
  if (facts.childElementCount > 0 && files) {
    box.appendChild(element('div', 'divider'));
  }
  if (files) {
    box.appendChild(files);
  }
  if (box.childElementCount > 0) {
    header.appendChild(box);
  }
  return header;
}

function buildFact(label, value) {
  const cell = element('div', 'fact');
  const text = element('div', 'factvalue', value);
  text.title = value; // long values are clipped on screen
  cell.append(element('div', 'factlabel', label), text);
  return cell;
}

/** Says which of three things left the page without an image. */
function buildNoImageNote(result) {
  const rootElement = Object.keys(result.metadata || {})[0] || '';
  const unreadable = result.unreadable || [];
  let text = 'No image objects in this product. Its label and any tables are below.';
  if (/^Product_(Bundle|Collection)/.test(rootElement)) {
    text = 'This label describes a bundle or a collection, not data. Its contents are below.';
  } else if (unreadable.length) {
    text =
      `The label describes data that could not be read: ${unreadable.join(', ')}. ` +
      'Files above shows which file, and the Notes tab says why.';
  }
  return element('p', 'notice', text);
}

function showError(text) {
  app.textContent = '';
  app.appendChild(element('pre', 'error', text));
}

function baseName(path) {
  return (path || '').split(/[\\/]/).pop();
}

/** True when a product identifier is the file name, with or without its extension. */
function isSameName(identifier, fileName) {
  const id = identifier.toLowerCase();
  const file = fileName.toLowerCase();
  return id === file || id === file.replace(/\.[^.]*$/, '');
}
