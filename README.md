# 🖼️ PixelForge AI — Free Open-Source Image Processing Tool

> A complete, production-ready AI image tool with **zero cost**.  
> No API keys. No subscriptions. No paid services. 100% open-source.

---

## ✨ Features

| Tool | Technology | What it does |
|------|-----------|-------------|
| **Background Removal** | `rembg` (U2Net) | Neural-network background segmentation |
| **Text Removal** | OpenCV MSER + TELEA/NS inpainting | Detect & erase text regions |
| **B&W Conversion** | Pillow + OpenCV | 5 styles: Standard, Hi-Contrast, Soft, Sepia, Infrared |
| **AI Colorization** | Zhang et al. 2016 (OpenCV DNN) | Deep learning color prediction for B&W photos |

**Frontend bonuses:** Dark/light mode · Drag-and-drop upload · Before/After comparison slider · History gallery · Auth (login/signup)

---

## 🏗️ Project Structure

```
ai-image-tool/
├── frontend/
│   ├── index.html          ← Full single-page app (Tailwind CSS + Vanilla JS)
│   └── app.js              ← All frontend logic
│
├── backend/
│   ├── app.py              ← Flask REST API
│   ├── requirements.txt    ← Python dependencies
│   ├── utils/
│   │   ├── __init__.py
│   │   └── image_processor.py  ← All 4 AI tools
│   └── models/
│       └── download_models.py  ← One-time model downloader
│
├── database/
│   └── db.sqlite           ← Auto-created on first run
│
├── render.yaml             ← Backend deployment (Render.com)
└── netlify.toml            ← Frontend deployment (Netlify)
```

---

## 🚀 Quick Start (Local)

### 1. Clone / Download

```bash
git clone https://github.com/yourname/pixelforge-ai.git
cd pixelforge-ai
```

### 2. Install Python dependencies

```bash
# Create a virtual environment (recommended)
python -m venv venv

# Activate it
# macOS/Linux:
source venv/bin/activate
# Windows:
venv\Scripts\activate

# Install all packages
pip install -r backend/requirements.txt
```

> **Note:** `rembg` will automatically download the U2Net model (~170 MB) on first use.

### 3. Download colorization model weights (optional but recommended)

```bash
python backend/models/download_models.py
```

This downloads the free Zhang et al. colorization Caffe model (~123 MB) from Berkeley.  
If you skip this step, colorization falls back to a warm-tone sepia effect.

### 4. Start the backend

```bash
python backend/app.py
```

You should see:
```
✅  Database initialised
🚀  Starting AI Image Tool backend on http://localhost:5000
```

### 5. Open the frontend

Just open `frontend/index.html` in your browser — no web server needed for development!

```bash
# macOS
open frontend/index.html

# Linux
xdg-open frontend/index.html

# Windows
start frontend/index.html
```

---

## 📦 API Reference

All endpoints accept and return JSON. Images are transmitted as base64-encoded data URLs.

### Health check
```
GET /api/health
→ { "status": "ok", "version": "1.0.0", "tools": [...] }
```

### Upload image
```
POST /api/upload
Content-Type: multipart/form-data
Body: image=<file>
→ { "session_id": "...", "preview": "data:image/png;base64,...", "info": {...} }
```

### Remove background
```
POST /api/remove-background
Body: { "image": "data:image/png;base64,...", "session_id": "..." }
→ { "success": true, "result": "data:image/png;base64,..." }
```

### Remove text
```
POST /api/remove-text
Body: { "image": "...", "method": "telea" }   # method: "telea" | "ns"
→ { "success": true, "result": "..." }
```

### Convert to B&W
```
POST /api/bw
Body: { "image": "...", "style": "standard" }
# style: "standard" | "high-contrast" | "soft" | "sepia" | "infrared"
→ { "success": true, "result": "..." }
```

### Colorize image
```
POST /api/colorize
Body: { "image": "...", "session_id": "..." }
→ { "success": true, "result": "..." }
```

### Auth
```
POST /api/auth/register   Body: { username, email, password }
POST /api/auth/login      Body: { email, password }
GET  /api/history         Returns processing history
```

---

## ☁️ Deployment (Free)

### Backend → Render.com

1. Push your repo to GitHub
2. Go to [render.com](https://render.com) and create a free account
3. Click **New → Web Service** → Connect GitHub repo
4. Render auto-detects `render.yaml` — just click **Deploy**
5. Copy your service URL: `https://pixelforge-ai.onrender.com`

> **Free tier note:** Render free tier spins down after 15 min of inactivity.  
> First request after sleep may take ~30 seconds to wake up.

### Frontend → Netlify

**Option A — Drag & Drop (easiest):**
1. Go to [netlify.com](https://netlify.com)
2. Drag the `frontend/` folder onto the Netlify deploy area
3. Done! Your site is live.

**Option B — Git integration:**
1. Push to GitHub
2. Connect to Netlify → set **Base directory: `frontend`** and **Publish directory: `frontend`**
3. Set your backend URL: In `frontend/index.html` or in the app, change the default URL to your Render URL.

### Alternative free platforms

| Platform | Type | Notes |
|---------|------|-------|
| [Railway.app](https://railway.app) | Backend | $5/month free credit |
| [Fly.io](https://fly.io) | Backend | Generous free tier |
| [Vercel](https://vercel.com) | Frontend | Great for static sites |
| [GitHub Pages](https://pages.github.com) | Frontend | Requires public repo |
| [Cloudflare Pages](https://pages.cloudflare.com) | Frontend | Unlimited bandwidth |

---

## ⚙️ Environment Variables

| Variable | Default | Description |
|---------|---------|-------------|
| `SECRET_KEY` | `dev-secret-key-change-in-prod` | Flask session secret |
| `PORT` | `5000` | Server port |

For production, set `SECRET_KEY` to a long random string:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

---

## 🧩 Dependencies

### Python (backend)
| Package | Version | Purpose |
|---------|---------|---------|
| `flask` | ≥3.0 | Web framework |
| `flask-cors` | ≥4.0 | CORS headers |
| `rembg` | ≥2.0.57 | Background removal (U2Net) |
| `opencv-python` | ≥4.9 | Text removal + colorization DNN |
| `Pillow` | ≥10.3 | Image I/O + B&W conversion |
| `numpy` | ≥1.26 | Array operations |
| `onnxruntime` | ≥1.17 | ONNX model runtime (used by rembg) |
| `gunicorn` | ≥21.2 | Production WSGI server |

### Frontend
| Library | Source | Purpose |
|---------|--------|---------|
| Tailwind CSS | CDN | Utility CSS framework |
| Google Fonts (Syne, DM Sans) | CDN | Typography |

---

## 🐛 Troubleshooting

**`rembg` model download fails:**
```bash
# Manually set the cache directory
export U2NET_HOME=~/.u2net
rembg i input.png output.png   # Forces download
```

**OpenCV colorization model download fails:**
```bash
# Download manually and place in backend/models/
wget "https://eecs.berkeley.edu/~rich.zhang/projects/2016_colorization/files/demo_v2/colorization_release_v2.caffemodel" \
     -O backend/models/colorization_release_v2.caffemodel
```

**CORS errors in browser:**
- Ensure the backend URL in the UI matches your running server
- Flask-CORS is configured to allow all origins — check it's installed

**Large images are slow:**
- Background removal with rembg on CPU takes ~3-8 seconds per image
- Colorization takes ~1-3 seconds
- Use a GPU machine for faster processing (install `onnxruntime-gpu`)

---

## 📄 License

MIT License — free to use, modify, and deploy commercially.

---

## 🙏 Credits

- **U2Net** — [Xuebao Wang et al.](https://github.com/xuebinqin/U-2-Net)
- **rembg** — [Daniel Gatis](https://github.com/danielgatis/rembg)
- **Colorization** — [Richard Zhang et al., UC Berkeley](https://richzhang.github.io/colorization/)
- **OpenCV** — [opencv.org](https://opencv.org)
