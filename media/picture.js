// The picture in its viewport, with the zoom controls above it and its
// name, size and data type below it.
import { element, icon } from './dom.js';

const ZOOM_MIN = 0.02; // 2%
const ZOOM_MAX = 8; // 800%
const ZOOM_STEP = 1.25; // one click of - or +
const WHEEL_RATE = 0.0015; // zoom change per pixel of wheel movement

const MINUS = 'M3.5 8h9';
const PLUS = 'M3.5 8h9M8 3.5v9';

/**
 * The picture in a scrolling viewport. It opens fitted: whole and never
 * enlarged. Ctrl or Cmd with the wheel zooms at the pointer, and a drag pans.
 */
export function createPicture() {
  const toolbar = element('div', 'toolbar');
  const viewport = element('div', 'viewport');
  const stage = element('div', 'stage');
  const picture = document.createElement('img');
  picture.draggable = false;
  stage.appendChild(picture);
  viewport.appendChild(stage);

  const fitButton = element('button', '', 'Fit');
  const oneButton = element('button', '', '1:1');
  const zoomOut = iconButton(MINUS, 'Zoom out');
  const zoomIn = iconButton(PLUS, 'Zoom in');
  const percent = element('span', 'percent');
  const pair = element('div', 'pair');
  pair.append(fitButton, oneButton);
  const zoom = element('div', 'zoom');
  zoom.append(zoomOut, percent, zoomIn);
  toolbar.append(pair, zoom, element('span', 'hint', 'Ctrl or Cmd + wheel zooms at the pointer. Drag to pan.'));

  const readout = element('div', 'readout');
  const about = element('span', 'about');
  readout.append(about);

  let image = null;
  let scale = 1; // screen pixels per preview pixel
  let fitted = true;

  function fitScale() {
    const room = viewport.getBoundingClientRect();
    const width = picture.naturalWidth || 1;
    const height = picture.naturalHeight || 1;
    const fit = Math.min(1, (room.width - 16) / width, (room.height - 16) / height);
    return Math.max(ZOOM_MIN, fit);
  }

  function apply() {
    picture.style.width = picture.naturalWidth * scale + 'px';
    picture.style.height = picture.naturalHeight * scale + 'px';
    // Smooth when shrunk, real pixels from 100% up.
    picture.classList.toggle('pixels', scale >= 1);
    percent.textContent = Math.round(scale * 100) + '%';
    fitButton.classList.toggle('active', fitted);
    oneButton.classList.toggle('active', !fitted && scale === 1);
    viewport.classList.toggle('pannable', viewport.scrollWidth > viewport.clientWidth ||
      viewport.scrollHeight > viewport.clientHeight);
  }

  function fit() {
    fitted = true;
    scale = fitScale();
    apply();
  }

  /** Zoom to a new scale, keeping the picture point under (x, y) where it is. */
  function zoomTo(next, x, y) {
    const before = picture.getBoundingClientRect();
    const px = (x - before.left) / scale;
    const py = (y - before.top) / scale;
    fitted = false;
    scale = Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, next));
    apply();
    const after = picture.getBoundingClientRect();
    viewport.scrollLeft += after.left + px * scale - x;
    viewport.scrollTop += after.top + py * scale - y;
  }

  function zoomAtCentre(next) {
    const room = viewport.getBoundingClientRect();
    zoomTo(next, room.left + room.width / 2, room.top + room.height / 2);
  }

  fitButton.addEventListener('click', fit);
  oneButton.addEventListener('click', () => zoomAtCentre(1));
  zoomOut.addEventListener('click', () => zoomAtCentre(scale / ZOOM_STEP));
  zoomIn.addEventListener('click', () => zoomAtCentre(scale * ZOOM_STEP));
  // The picture's size is known only once it is decoded.
  picture.addEventListener('load', fit);
  // Refit when the tab is resized, unless the user has zoomed.
  new ResizeObserver(() => {
    if (fitted && image) {
      fit();
    }
  }).observe(viewport);

  viewport.addEventListener('wheel', (event) => {
    if (!(event.ctrlKey || event.metaKey)) {
      return; // a plain wheel scrolls
    }
    event.preventDefault();
    zoomTo(scale * Math.exp(-event.deltaY * WHEEL_RATE), event.clientX, event.clientY);
  }, { passive: false });

  let drag = null;
  viewport.addEventListener('pointerdown', (event) => {
    if (event.button !== 0 || !viewport.classList.contains('pannable')) {
      return;
    }
    drag = { x: event.clientX, y: event.clientY, left: viewport.scrollLeft, top: viewport.scrollTop };
    viewport.setPointerCapture(event.pointerId);
    viewport.classList.add('dragging');
  });
  viewport.addEventListener('pointermove', (event) => {
    if (drag) {
      viewport.scrollLeft = drag.left - (event.clientX - drag.x);
      viewport.scrollTop = drag.top - (event.clientY - drag.y);
    }
  });
  const endDrag = () => {
    drag = null;
    viewport.classList.remove('dragging');
  };
  viewport.addEventListener('pointerup', endDrag);
  viewport.addEventListener('pointercancel', endDrag);

  function show(next) {
    image = next;
    picture.src = 'data:image/png;base64,' + image.png_base64;
    picture.alt = image.name;
    about.replaceChildren(
      element('span', 'value', image.name),
      ` · ${image.shape.join(' x ')} · ${image.dtype}`
    );
    about.title = image.dtype_raw || '';
  }

  return { toolbar, viewport, readout, show };
}

function iconButton(pathData, label) {
  const button = element('button', 'iconbutton');
  button.setAttribute('aria-label', label);
  button.title = label;
  button.appendChild(icon(pathData));
  return button;
}
