// The image section: band tabs, the picture, and under it how the picture
// was made from the data.
import { element, icon } from './dom.js';
import { createPicture } from './picture.js';

const INFO = 'M8 1.5a6.5 6.5 0 1 0 0 13a6.5 6.5 0 1 0 0-13M8 7v4.5M8 4.6v.2';

/** The whole image section, or null when the product has no images. */
export function buildImage(images) {
  if (!images || images.length === 0) {
    return null;
  }

  const section = element('section', 'image');
  const tabs = element('div', 'bandtabs');
  const picture = createPicture();
  const details = element('div', 'details');
  section.append(picture.toolbar, tabs, picture.viewport, picture.readout, details);

  if (images.length > 1) {
    images.forEach((image, index) => {
      const tab = element('button', '', image.name);
      tab.addEventListener('click', () => select(index));
      tabs.appendChild(tab);
    });
  } else {
    tabs.remove();
  }

  function select(index) {
    picture.show(images[index]);
    details.replaceChildren(...describe(images[index]));
    Array.from(tabs.children).forEach((tab, position) =>
      tab.classList.toggle('active', position === index)
    );
  }

  select(0);
  return section;
}

/**
 * How the picture relates to the data: what was left out or changed, then
 * the stretch. Every value comes from the reader.
 */
function describe(image) {
  if (image.kind === 'browse') {
    return [caveat(
      'This is the quick-look image the archive published, shown exactly as they ' +
        'rendered it. Nothing was measured or rescaled here.'
    )];
  }

  // A downsampled preview was stretched from its own pixels.
  const scope = image.downsampled ? ' in the preview' : '';
  const excluded = image.excluded_fraction || 0;
  const nodes = [];
  if (excluded >= 1) {
    nodes.push(caveat('Every pixel holds a special or missing value, so there was nothing to stretch.'));
  } else if (excluded > 0) {
    const share = excluded < 0.001 ? 'Fewer than 0.1%' : `${(excluded * 100).toFixed(1)}%`;
    const reasons = image.declared_range
      ? 'special or missing values, or values outside the range the label declares'
      : 'special or missing values';
    nodes.push(caveat(
      `${share} of the pixels${scope} are left out of the stretch and shown ` +
        `as a checkerboard: they hold ${reasons}.`
    ));
  }

  const changes = [];
  if (image.orientation) {
    changes.push(`the picture was ${image.orientation} to match the orientation the label declares`);
  }
  if (image.downsampled) {
    changes.push('the preview is downsampled, so zooming in will not recover the full detail');
  }
  if (changes.length) {
    nodes.push(caveat(sentence(changes)));
  }

  if (excluded < 1) {
    nodes.push(stretchLine(image, scope));
  }
  return nodes;
}

/** Which values became black and white, and which were left out. */
function stretchLine(image, scope) {
  const [black, white] = image.stretch;
  const [low, high] = (image.percentiles || []).map(format);
  let note = low ? `(${low} to ${high} percentile of the valid pixels${scope})` : '';
  if (low && image.flat) {
    note = `(${low} and ${high} percentile are both ${format(black)}, so white is set one above)`;
  }
  const line = element('div', 'stretch');
  line.append(fact('Stretch', `black at ${format(black)}, white at ${format(white)}`, note));
  if (image.specials && image.specials.length) {
    const plural = image.specials.length > 1 ? 'special values' : 'special value';
    line.append(fact('Left out', image.specials.map(format).join(', '), `(${plural} the label declares)`));
  }
  if (image.declared_range) {
    const [min, max] = image.declared_range;
    line.append(fact('Left out', `values outside ${format(min)} to ${format(max)}`,
      '(the minimum and maximum the label declares)'));
  }
  return line;
}

function caveat(text) {
  const node = element('p', 'caveat');
  node.append(icon(INFO), element('span', '', text));
  return node;
}

/** A label, a value read from the product, and what the value means. */
function fact(label, value, note) {
  const node = element('span', 'fact');
  node.append(element('span', 'label', label), ' ', element('span', 'value', value));
  if (note) {
    node.append(' ', element('span', 'label', note));
  }
  return node;
}

function sentence(parts) {
  const text =
    parts.length === 1 ? parts[0] : parts.slice(0, -1).join(', ') + ', and ' + parts[parts.length - 1];
  return text.charAt(0).toUpperCase() + text.slice(1) + '.';
}

/** A data value as text: whole numbers as they are, others to six significant digits. */
function format(value) {
  if (typeof value !== 'number' || Number.isInteger(value)) {
    return String(value);
  }
  return String(Number(value.toPrecision(6)));
}
