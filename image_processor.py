"""
Image Processing Utilities
All tools use 100% free, open-source libraries.

Libraries used:
  - rembg          → Background removal (U2Net model)
  - opencv-python  → Text removal (inpainting), B&W conversion
  - Pillow (PIL)   → Image I/O and manipulation
  - numpy          → Array operations
  - scikit-image   → Additional image processing
"""

import io
import os
import urllib.request
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

# ─── Optional heavy imports (graceful fallback) ────────────────────────────────
try:
    from rembg import remove as rembg_remove
    REMBG_AVAILABLE = True
except ImportError:
    REMBG_AVAILABLE = False
    print("[WARN] rembg not installed. Background removal will use fallback.")

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False
    print("[WARN] opencv-python not installed. Some features limited.")


# ─── Model paths for OpenCV colorization ──────────────────────────────────────
MODEL_DIR    = os.path.join(os.path.dirname(__file__), "..", "models")
PROTO_PATH   = os.path.join(MODEL_DIR, "colorization_deploy_v2.prototxt")
MODEL_PATH   = os.path.join(MODEL_DIR, "colorization_release_v2.caffemodel")
HULL_PATH    = os.path.join(MODEL_DIR, "pts_in_hull.npy")

# Public model URLs (free, hosted by OpenCV / GitHub)
MODEL_URLS = {
    PROTO_PATH: "https://raw.githubusercontent.com/richzhang/colorization/caffe/colorization/models/colorization_deploy_v2.prototxt",
    MODEL_PATH: "https://eecs.berkeley.edu/~rich.zhang/projects/2016_colorization/files/demo_v2/colorization_release_v2.caffemodel",
    HULL_PATH:  "https://github.com/richzhang/colorization/raw/caffe/colorization/resources/pts_in_hull.npy",
}

os.makedirs(MODEL_DIR, exist_ok=True)


# ─── Utility helpers ──────────────────────────────────────────────────────────
def bytes_to_pil(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data)).convert("RGBA")


def pil_to_bytes(img: Image.Image, fmt: str = "PNG") -> bytes:
    buf = io.BytesIO()
    if fmt.upper() == "PNG":
        img.save(buf, format="PNG", optimize=True)
    else:
        img = img.convert("RGB")
        img.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


def pil_to_cv2(img: Image.Image) -> np.ndarray:
    """PIL → OpenCV BGR array."""
    rgb = np.array(img.convert("RGB"))
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def cv2_to_pil(arr: np.ndarray) -> Image.Image:
    """OpenCV BGR → PIL."""
    rgb = cv2.cvtColor(arr, cv2.COLOR_BGR2RGB)
    return Image.fromarray(rgb)


def get_image_info(data: bytes) -> dict:
    try:
        img = Image.open(io.BytesIO(data))
        return {
            "width":  img.width,
            "height": img.height,
            "format": img.format or "PNG",
            "mode":   img.mode,
            "size_kb": round(len(data) / 1024, 1),
        }
    except Exception:
        return {}


# ─── 1. Background Removal ────────────────────────────────────────────────────
def remove_background(image_bytes: bytes) -> bytes:
    """
    Remove image background using rembg (U2Net neural network).
    Falls back to simple edge-based segmentation if rembg unavailable.
    """
    if REMBG_AVAILABLE:
        # rembg handles everything internally (downloads U2Net model on first run)
        result = rembg_remove(image_bytes)
        return result

    # ── Fallback: GrabCut segmentation via OpenCV ──────────────────────────
    if not CV2_AVAILABLE:
        raise RuntimeError("Neither rembg nor opencv-python is installed.")

    img_pil = bytes_to_pil(image_bytes).convert("RGB")
    img_cv  = pil_to_cv2(img_pil)
    h, w    = img_cv.shape[:2]

    # GrabCut: mark a rectangle (85% of image) as probable foreground
    mask   = np.zeros((h, w), np.uint8)
    bgdModel = np.zeros((1, 65), np.float64)
    fgdModel = np.zeros((1, 65), np.float64)
    margin = int(min(h, w) * 0.07)
    rect   = (margin, margin, w - 2 * margin, h - 2 * margin)
    cv2.grabCut(img_cv, mask, rect, bgdModel, fgdModel, 10, cv2.GC_INIT_WITH_RECT)

    final_mask = np.where((mask == 2) | (mask == 0), 0, 255).astype("uint8")

    # Smooth edges
    kernel     = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    final_mask = cv2.morphologyEx(final_mask, cv2.MORPH_CLOSE, kernel, iterations=2)
    final_mask = cv2.GaussianBlur(final_mask, (5, 5), 0)

    # Combine with RGBA
    rgba = cv2.cvtColor(img_cv, cv2.COLOR_BGR2BGRA)
    rgba[:, :, 3] = final_mask

    result_pil = Image.fromarray(cv2.cvtColor(rgba, cv2.COLOR_BGRA2RGBA))
    return pil_to_bytes(result_pil, "PNG")


# ─── 2. Text Removal (Inpainting) ────────────────────────────────────────────
def remove_text(image_bytes: bytes, method: str = "telea") -> bytes:
    """
    Detect and remove text regions from an image using:
      1. MSER (Maximally Stable Extremal Regions) text detection
      2. OpenCV inpainting (TELEA or Navier-Stokes)

    method: 'telea' (fast, photorealistic) | 'ns' (Navier-Stokes, smoother)
    """
    if not CV2_AVAILABLE:
        raise RuntimeError("opencv-python is required for text removal.")

    img_pil = bytes_to_pil(image_bytes).convert("RGB")
    img_cv  = pil_to_cv2(img_pil)
    h, w    = img_cv.shape[:2]

    gray = cv2.cvtColor(img_cv, cv2.COLOR_BGR2GRAY)

    # ── Stage 1: MSER-based text region detection ──────────────────────────
    mask = np.zeros((h, w), dtype=np.uint8)

    mser = cv2.MSER_create(
        _delta=5,
        _min_area=40,
        _max_area=int(h * w * 0.10),
    )
    regions, _ = mser.detectRegions(gray)

    for pts in regions:
        x, y, rw, rh = cv2.boundingRect(pts)
        aspect = rw / max(rh, 1)
        # Filter: text-like aspect ratios + small-to-medium height
        if 0.1 < aspect < 20 and 8 < rh < h * 0.5:
            # Expand mask slightly for cleaner inpaint
            pad = 3
            x1, y1 = max(0, x - pad), max(0, y - pad)
            x2, y2 = min(w, x + rw + pad), min(h, y + rh + pad)
            mask[y1:y2, x1:x2] = 255

    # ── Stage 2: Threshold + contour refinement ────────────────────────────
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    edges     = cv2.Canny(gray, 50, 200)
    combined  = cv2.bitwise_or(thresh, edges)

    # Find rectangular contours (text-like)
    contours, _ = cv2.findContours(combined, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for cnt in contours:
        x, y, cw, ch = cv2.boundingRect(cnt)
        area   = cw * ch
        aspect = cw / max(ch, 1)
        if 0.1 < aspect < 30 and 5 < ch < h * 0.3 and area < h * w * 0.05:
            cv2.rectangle(mask, (x, y), (x + cw, y + ch), 255, -1)

    # Dilate mask to cover text edges
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    mask   = cv2.dilate(mask, kernel, iterations=2)

    # ── Stage 3: Inpaint ───────────────────────────────────────────────────
    flag = cv2.INPAINT_TELEA if method.lower() == "telea" else cv2.INPAINT_NS
    result = cv2.inpaint(img_cv, mask, inpaintRadius=5, flags=flag)

    result_pil = cv2_to_pil(result)
    return pil_to_bytes(result_pil, "PNG")


# ─── 3. Black & White Conversion ─────────────────────────────────────────────
def convert_to_bw(image_bytes: bytes, style: str = "standard") -> bytes:
    """
    Convert image to black & white with multiple style options.

    style:
      'standard'      → Luminosity-weighted grayscale (natural look)
      'high-contrast' → Boosted contrast + sharpened
      'soft'          → Low contrast, slightly blurred (film print feel)
      'sepia'         → Warm brown-toned B&W
      'infrared'      → Bright foliage, dark sky (simulated)
    """
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")

    if style == "standard":
        result = ImageOps.grayscale(img)

    elif style == "high-contrast":
        gray      = ImageOps.grayscale(img)
        contrast  = ImageEnhance.Contrast(gray).enhance(2.2)
        sharpness = ImageEnhance.Sharpness(contrast).enhance(1.8)
        result    = ImageOps.autocontrast(sharpness, cutoff=2)

    elif style == "soft":
        gray     = ImageOps.grayscale(img)
        contrast = ImageEnhance.Contrast(gray).enhance(0.75)
        result   = contrast.filter(ImageFilter.GaussianBlur(radius=0.6))

    elif style == "sepia":
        gray = ImageOps.grayscale(img)
        r    = gray.point(lambda x: min(255, int(x * 1.1)))
        g    = gray.point(lambda x: min(255, int(x * 0.9)))
        b    = gray.point(lambda x: min(255, int(x * 0.7)))
        result = Image.merge("RGB", (r, g, b))

    elif style == "infrared":
        # Swap channel weights: heavily weight green (vegetation) channel
        if CV2_AVAILABLE:
            img_cv = pil_to_cv2(img)
            b, g, red = cv2.split(img_cv)
            # Infrared: green -> bright, red -> medium, blue -> dark
            infrared = cv2.addWeighted(g, 0.60, red, 0.30, 0)
            infrared = cv2.add(infrared, (b * 0.10).astype(np.uint8))
            result   = Image.fromarray(infrared)
        else:
            result = ImageOps.grayscale(img)

    else:
        result = ImageOps.grayscale(img)

    return pil_to_bytes(result.convert("RGB"), "PNG")


# ─── 4. AI Colorization ───────────────────────────────────────────────────────
def _download_model(url: str, path: str):
    """Download a model file with progress output."""
    if os.path.exists(path):
        return
    print(f"[MODEL] Downloading {os.path.basename(path)} ...")
    try:
        urllib.request.urlretrieve(url, path)
        print(f"[MODEL] Saved → {path}")
    except Exception as e:
        print(f"[MODEL] Download failed for {path}: {e}")
        raise


def _load_colorization_model():
    """Load Zhang et al. 2016 colorization model (OpenCV DNN)."""
    for path, url in MODEL_URLS.items():
        _download_model(url, path)

    net = cv2.dnn.readNetFromCaffe(PROTO_PATH, MODEL_PATH)

    pts        = np.load(HULL_PATH)
    class8     = net.getLayerId("class8_ab")
    conv8      = net.getLayerId("conv8_313_rh")
    pts        = pts.transpose().reshape(2, 313, 1, 1)
    net.getLayer(class8).blobs = [pts.astype("float32")]
    net.getLayer(conv8).blobs  = [np.full([1, 313], 2.606, dtype="float32")]
    return net


def colorize_image(image_bytes: bytes) -> bytes:
    """
    Colorize a B&W (or faded) photo using the Zhang et al. (2016) deep learning
    model bundled with OpenCV. Free, no API keys required.

    Falls back to a hue-based warm tint if the model files are unavailable.
    """
    if not CV2_AVAILABLE:
        raise RuntimeError("opencv-python is required for colorization.")

    img_pil = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    img_cv  = pil_to_cv2(img_pil)

    # ── Try loading the Caffe model ────────────────────────────────────────
    try:
        net = _load_colorization_model()

        # Convert to LAB colour space
        scaled   = img_cv.astype("float32") / 255.0
        lab      = cv2.cvtColor(scaled, cv2.COLOR_BGR2LAB)
        L        = lab[:, :, 0]

        # Resize to network input size
        L_resized = cv2.resize(L, (224, 224)) - 50
        net.setInput(cv2.dnn.blobFromImage(L_resized))
        ab = net.forward()[0, :, :, :].transpose((1, 2, 0))

        # Resize ab back to original size
        ab = cv2.resize(ab, (img_cv.shape[1], img_cv.shape[0]))

        # Merge L + predicted ab
        output_lab        = np.concatenate([L[:, :, np.newaxis], ab], axis=2)
        output_bgr        = np.clip(cv2.cvtColor(output_lab, cv2.COLOR_LAB2BGR), 0, 1)
        output_uint8      = (output_bgr * 255).astype("uint8")

        result_pil = cv2_to_pil(output_uint8)
        return pil_to_bytes(result_pil, "PNG")

    except Exception as e:
        print(f"[WARN] DNN colorization failed ({e}), using enhanced fallback.")

    # ── Fallback: histogram-equalised warm-tone colorization ───────────────
    gray      = cv2.cvtColor(img_cv, cv2.COLOR_BGR2GRAY)
    eq        = cv2.equalizeHist(gray)
    blurred   = cv2.GaussianBlur(eq, (0, 0), 3)
    enhanced  = cv2.addWeighted(eq, 1.5, blurred, -0.5, 0)

    # Create a warm tone (sepia + slight colour overlay)
    pil_gray  = Image.fromarray(enhanced).convert("RGB")
    r = pil_gray.split()[0].point(lambda x: min(255, int(x * 1.08)))
    g = pil_gray.split()[1].point(lambda x: min(255, int(x * 0.95)))
    b = pil_gray.split()[2].point(lambda x: min(255, int(x * 0.78)))
    result    = Image.merge("RGB", (r, g, b))

    return pil_to_bytes(result, "PNG")
