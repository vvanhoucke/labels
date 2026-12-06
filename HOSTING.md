# Hosting & Deployment Guide

## Option 1 (Recommended): Direct Hosting on GitHub Pages (`https://vvanhoucke.github.io/labels/`)

All **8,449** pre-resized web JPEGs total **396.3 MB** (~48 KB average, max 484 KB), and the entire static site (images + JSON catalog + HTML/CSS/JS) is **~401 MB** total:
- Well under GitHub Pages' **1 GB** recommended site limit.
- Every single file is well under GitHub's **100 MB** per-file limit (the largest file is `data/catalog.json` at **2.2 MB**).
- Images are sharded into 256 folders (`images/00/` through `images/ff/`, ~33 files each) so directory listings stay fast.
- All asset paths are strictly relative (`./images/...`, `./data/...`), and `.nojekyll` disables Jekyll processing.

### Steps to Publish to GitHub Pages

```bash
git add .
git commit -m "Initial release of Éthylabélophile wine label archive"
git branch -M main
git remote add origin https://github.com/vvanhoucke/labels.git
git push -u origin main
```

Then on GitHub:
1. Open `https://github.com/vvanhoucke/labels/settings/pages`
2. Under **Build and deployment → Source**, choose **Deploy from a branch**
3. Select branch **`main`** and folder **`/ (root)`**, then click **Save**.
4. Within 1–2 minutes, the site will be live at **`https://vvanhoucke.github.io/labels/`**.

---

## Alternative Image Hosting Options (If You Later Upgrade to Full-Resolution Scans or Want a Tiny Git Repo)

If you decide later to swap in the high-resolution Drive scans (~1.5–2.5 GB) or keep the `vvanhoucke/labels` Git repository under a few megabytes, the app supports external image hosting via a **single-line edit** in `js/config.js`:

```js
export const CONFIG = {
  IMAGE_BASE_URL: 'https://pub-xxxxxxxxxxxxxxxx.r2.dev/images',
  ...
};
```

### Alternative A: GitHub Pages (App + JSON) + Cloudflare R2 (Images) — Best Free CDN Setup
- **Why**: Cloudflare R2 includes **10 GB free storage** and **$0 egress fees** (unlimited bandwidth), with fast global HTTP/2 CDN delivery.
- **How**:
  1. Create an R2 bucket (e.g. `wine-labels-images`) and enable Public Development URL or a custom domain.
  2. Upload the `images/` directory using `rclone copy ./images r2:ethylabelophile-images/images` or Wrangler.
  3. Update `IMAGE_BASE_URL` in `js/config.js` to point to that bucket URL.
  4. Add `images/` to `.gitignore` so the Git repo stays ~12 MB.

### Alternative B: Cloudflare Pages (Whole Site)
- **Why**: Supports up to 20,000 files per deployment (8,449 images + assets fits comfortably) with global edge caching and 25 MB max single-file size.
- **How**: Connect the repository in Cloudflare Dashboard → Pages or deploy via `wrangler pages deploy .`.

### Alternative C: Backblaze B2 + Cloudflare CDN
- **Why**: 10 GB free B2 storage + free egress via the Bandwidth Alliance when proxied through Cloudflare.
