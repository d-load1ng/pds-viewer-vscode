// The Files section of the product box: the files the product is made of,
// the objects inside each as the label declares them, and which of them
// the page shows.
import { element, icon } from './dom.js';

const ICONS = {
  label: 'M4 1.5h5.5l3 3v10H4z M9.5 1.5v3h3 M6 8h4.5 M6 10.5h4.5',
  data: 'M4 1.5h5.5l3 3v10H4z M9.5 1.5v3h3 M6 8h1.5 M9 8h1.5 M6 10.5h1.5 M9 10.5h1.5',
  image: 'M2.5 3.5h11v9h-11z M2.5 10.5l3-3 2.5 2.5 2-2 3.5 3.5',
  table: 'M2.5 3.5h11v9h-11z M2.5 6.5h11 M2.5 9.5h11 M6.5 3.5v9',
  other: 'M3 4h10 M3 7h10 M3 10h7',
};

const ROLES = { label: 'Label', data: 'Data', 'label and data': 'Label and data' };

/** The section, with the reader that read the files in its heading. */
export function buildFiles(files, reader, standard) {
  if (!files || files.length === 0) {
    return null;
  }
  const head = element('div', 'fileshead');
  head.append(element('span', 'factlabel', 'Files'));
  if (reader) {
    const chip = element('span', 'chip', 'Read with ');
    chip.append(element('span', 'value', reader));
    head.append(chip);
  }

  const list = element('ul', 'filelist');
  for (const file of files) {
    list.append(fileRow(file, standard));
    if (file.objects.length) {
      const objects = element('ul', 'objects');
      file.objects.forEach((obj) => objects.append(objectRow(obj)));
      const holder = document.createElement('li');
      holder.append(objects);
      list.append(holder);
    }
  }

  const section = element('div', 'files');
  section.append(head, list);
  return section;
}

function fileRow(file, standard) {
  const parts = [ROLES[file.role] || file.role];
  if (file.role !== 'data' && standard && standard !== 'unknown') {
    parts.push(standard);
  }
  if (file.role !== 'label' && file.bytes !== null) {
    parts.push(formatBytes(file.bytes));
  }
  const status = file.bytes === null ? 'missing' : file.status;
  const row = buildRow(file.role === 'data' ? ICONS.data : ICONS.label, file.name, parts, status);
  if (file.bytes !== null) {
    row.title = `${file.name}: ${file.bytes.toLocaleString('en-US')} bytes`;
  }
  return row;
}

function objectRow(obj) {
  const offset = obj.offset === null ? '' : `at byte ${obj.offset.toLocaleString('en-US')}`;
  const row = buildRow(iconFor(obj), obj.name, [obj.kind, obj.size, obj.type, offset], obj.status);
  row.classList.add('object');
  return row;
}

/** Icon, name, then what the label says about it and what the page did with it. */
function buildRow(path, name, parts, status) {
  const row = element('li', 'filerow');
  const title = element('span', 'name', name);
  title.title = name;
  const detail = element('span', 'detail');
  detail.append(element('span', '', parts.filter(Boolean).join(' · ')));
  if (status) {
    const bad = status === 'missing' || status === 'could not be read';
    detail.append(element('span', bad ? 'flag bad' : 'flag', status));
  }
  row.append(icon(path), title, detail);
  return row;
}

function iconFor(obj) {
  const words = `${obj.kind} ${obj.name}`.toLowerCase();
  if (words.includes('table')) {
    return ICONS.table;
  }
  return words.includes('image') || words.includes('array') ? ICONS.image : ICONS.other;
}

/** Bytes in decimal units, as file managers show them: 2108160 is 2.1 MB. */
function formatBytes(bytes) {
  if (bytes < 1000) {
    return `${bytes} bytes`;
  }
  const units = ['kB', 'MB', 'GB', 'TB'];
  let value = bytes / 1000;
  let unit = 0;
  while (value >= 1000 && unit < units.length - 1) {
    value /= 1000;
    unit += 1;
  }
  return `${value < 10 ? value.toFixed(1) : Math.round(value)} ${units[unit]}`;
}
