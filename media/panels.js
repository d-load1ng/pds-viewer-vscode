// The tabs below the image: Label, Tables and Notes. Each panel is built
// once and hidden when not selected, so the label keeps its scroll and filter.
import { element, icon } from './dom.js';

/** Arrays longer than this are folded behind a "N values" toggle. */
const ARRAY_PREVIEW = 6;

/** Label levels open when the page opens: the root and its sections. */
const OPEN_LEVELS = 2;

const SEARCH = 'M7 2.8a4.2 4.2 0 1 0 0 8.4a4.2 4.2 0 1 0 0-8.4M10.2 10.2l3.3 3.3';

/** The tab strip with its panels, or null when there is nothing to show. */
export function buildPanels(result) {
  const panels = [];
  if (result.metadata && Object.keys(result.metadata).length) {
    panels.push({ name: 'Label', node: buildLabel(result.metadata) });
  }
  if (result.tables && result.tables.length) {
    panels.push({ name: 'Tables', count: result.tables.length, node: buildTables(result.tables) });
  }
  if (result.warnings && result.warnings.length) {
    panels.push({ name: 'Notes', count: result.warnings.length, node: buildNotes(result.warnings) });
  }
  if (panels.length === 0) {
    return null;
  }

  const section = element('section', 'panels');
  const strip = element('div', 'tabs');
  strip.setAttribute('role', 'tablist');
  const body = element('div', 'panelbody');

  panels.forEach((panel, index) => {
    const tab = element('button', '', panel.name);
    tab.setAttribute('role', 'tab');
    if (panel.count) {
      tab.append(' ', element('span', 'count', String(panel.count)));
    }
    tab.addEventListener('click', () => select(index));
    strip.appendChild(tab);
    body.appendChild(panel.node);
  });

  function select(index) {
    Array.from(strip.children).forEach((tab, position) => {
      tab.classList.toggle('active', position === index);
      tab.setAttribute('aria-selected', String(position === index));
    });
    Array.from(body.children).forEach((node, position) =>
      node.classList.toggle('hidden', position !== index)
    );
  }

  section.append(strip, body);
  select(0);
  return section;
}

function buildLabel(metadata) {
  const panel = element('div', 'panel');
  const search = element('label', 'search');
  const input = document.createElement('input');
  input.type = 'text';
  input.placeholder = 'Filter keys and values';
  input.setAttribute('aria-label', 'Filter the label');
  search.append(icon(SEARCH), input);

  const tree = element('div', 'tree');
  tree.appendChild(buildBranch(metadata, 0));
  input.addEventListener('input', () => filter(tree, input.value));

  panel.append(search, tree);
  return panel;
}

function buildBranch(node, depth) {
  const fragment = document.createDocumentFragment();
  for (const [key, value] of Object.entries(node)) {
    fragment.appendChild(isBranch(value) ? buildNode(key, value, depth) : buildRow(key, value, depth));
  }
  return fragment;
}

/** A nested object, collapsible; its children hang from a guide line. */
function buildNode(key, value, depth) {
  const node = element('details', 'node');
  node.open = depth < OPEN_LEVELS;
  const children = element('div', 'children');
  children.appendChild(buildBranch(value, depth + 1));
  node.append(element('summary', '', key), children);
  return node;
}

function buildRow(key, value, depth) {
  const row = element('div', 'row');
  // The key column narrows as rows nest, so values line up at every level.
  row.style.setProperty('--depth', String(depth));
  row.appendChild(element('span', 'key', key));

  // Long arrays, such as footprint coordinates, are folded.
  if (Array.isArray(value) && value.length > ARRAY_PREVIEW) {
    const holder = element('details', 'array');
    holder.append(element('summary', '', `${value.length} values`), element('div', 'value', value.join(', ')));
    row.appendChild(holder);
    return row;
  }

  row.appendChild(element('span', 'value', Array.isArray(value) ? value.join(', ') : String(value)));
  return row;
}

function isBranch(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

/** Hide the rows that do not match and open every node that still shows one. */
function filter(tree, query) {
  const needle = query.trim().toLowerCase();

  tree.querySelectorAll('.row').forEach((row) => {
    const matches = !needle || row.textContent.toLowerCase().includes(needle);
    row.classList.toggle('hidden', !matches);
  });

  tree.querySelectorAll('details.node').forEach((node) => {
    const visible = node.querySelectorAll('.row:not(.hidden)').length > 0;
    node.classList.toggle('hidden', Boolean(needle) && !visible);
    if (needle && visible) {
      node.open = true;
    }
  });
}

function buildTables(tables) {
  const panel = element('div', 'panel');
  for (const table of tables) {
    panel.appendChild(element('div', 'caption',
      `${table.name}: ${table.n_rows} rows, the first ${table.head.length} shown`));

    const grid = document.createElement('table');
    grid.appendChild(tableRow('th', table.columns));
    for (const values of table.head) {
      grid.appendChild(tableRow('td', values));
    }
    const scroller = element('div', 'tablewrap');
    scroller.appendChild(grid);
    panel.appendChild(scroller);
  }
  return panel;
}

function tableRow(cellTag, values) {
  const row = document.createElement('tr');
  for (const value of values) {
    row.appendChild(element(cellTag, '', value));
  }
  return row;
}

function buildNotes(warnings) {
  const panel = element('div', 'panel');
  for (const text of warnings) {
    panel.appendChild(element('p', 'note', text));
  }
  return panel;
}
