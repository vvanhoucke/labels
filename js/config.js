/**
 * Configuration for the static wine label archive.
 *
 * Hosting flexibility:
 *   By default, images are served directly from `./images/<hash[:2]>/<hash>.jpg`
 *   on GitHub Pages (https://vvanhoucke.github.io/labels/).
 *
 *   If you later add full-resolution scans or move images to Cloudflare R2 / CDN,
 *   change `IMAGE_BASE_URL` below to your bucket's public URL (no trailing slash),
 *   e.g. 'https://pub-xxxxxxxxxxxxxxxx.r2.dev/images'.
 */
export const CONFIG = {
  IMAGE_BASE_URL: './images',
  PAGE_SIZE: 60,
  MAP_DEFAULT_CENTER: [2.5, 46.5],
  MAP_DEFAULT_ZOOM: 4.5,
};

/**
 * Resolve the relative (or CDN) image URL for a given label hash ID.
 * @param {string} id - 32-char MD5 hex hash of the original archive path.
 * @returns {string}
 */
export function getImageUrl(id) {
  return `${CONFIG.IMAGE_BASE_URL}/${id.slice(0, 2)}/${id}.jpg`;
}
