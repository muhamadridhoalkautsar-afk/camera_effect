import argparse
import random
import time
from collections import deque
from itertools import combinations

import cv2
import mediapipe as mp
import numpy as np

# ----------------------------------------------------------------------------
# Konfigurasi (silakan di-tuning)
# ----------------------------------------------------------------------------
WRIST, THUMB_TIP, INDEX_TIP, MIDDLE_MCP = 0, 4, 8, 9

MERGE_RATIO = 0.55      # 4 ujung jari dianggap "menyatu" jika jarak maksimalnya < ratio * ukuran tangan
OPEN_RATIO = 0.90       # dianggap "terbuka lagi" jika jarak maksimalnya > ratio * ukuran tangan
SMOOTH = 0.45           # 0..1, makin besar makin responsif (makin kecil makin halus)

THROW_RATIO = 1.20      # ukuran tangan harus membesar sekian kali ...
THROW_WINDOW = 0.45     # ... dalam sekian detik (tangan maju ke arah kamera)
THROW_COOLDOWN = 1.2    # jeda minimal antar lemparan (detik)
REARM_LOST_TIME = 0.4   # tangan harus hilang segini lama sebelum segi empat boleh kembali (detik)


# ----------------------------------------------------------------------------
# Efek video (semua menerima & mengembalikan gambar BGR uint8)
# ----------------------------------------------------------------------------
def fx_glitch(img):
    h, w = img.shape[:2]
    if h < 8 or w < 8:
        return cv2.bitwise_not(img)
    out = img.copy()
    # pisah channel warna (RGB split)
    dx = random.randint(2, max(3, w // 12))
    out[:, :, 0] = np.roll(img[:, :, 0], dx, axis=1)
    out[:, :, 2] = np.roll(img[:, :, 2], -dx, axis=1)
    # potongan horizontal yang bergeser acak
    for _ in range(random.randint(2, 6)):
        y0 = random.randint(0, h - 2)
        y1 = min(h, y0 + random.randint(2, max(3, h // 6)))
        out[y0:y1] = np.roll(out[y0:y1], random.randint(-w // 4, w // 4), axis=1)
        if random.random() < 0.2:
            out[y0:y1] = 255 - out[y0:y1]
    return out


def fx_negative(img):
    return cv2.bitwise_not(img)


def fx_thermal(img):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return cv2.applyColorMap(gray, cv2.COLORMAP_INFERNO)


def fx_pixelate(img):
    h, w = img.shape[:2]
    small = cv2.resize(img, (max(1, w // 14), max(1, h // 14)), interpolation=cv2.INTER_LINEAR)
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)


def fx_neon(img):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 80, 160)
    edges = cv2.dilate(edges, None)
    glow = cv2.GaussianBlur(edges, (0, 0), 3)
    neon = cv2.merge([np.maximum(edges, glow), glow // 4, edges])
    dim = (img * 0.2).astype(np.uint8)
    return cv2.add(neon, dim)


def fx_vhs(img):
    out = cv2.blur(img, (7, 1))
    out[:, :, 0] = np.roll(out[:, :, 0], 3, axis=1)
    out[:, :, 2] = np.roll(out[:, :, 2], -3, axis=1)
    out[::3] = (out[::3] * 0.55).astype(np.uint8)  # scanline
    noise = np.random.randint(0, 30, img.shape[:2], dtype=np.uint8)
    return cv2.add(out, cv2.merge([noise, noise, noise]))


EFFECTS = [
    ("GLITCH", fx_glitch),
    ("NEGATIVE", fx_negative),
    ("THERMAL", fx_thermal),
    ("PIXELATE", fx_pixelate),
    ("NEON EDGES", fx_neon),
    ("VHS", fx_vhs),
]


# ----------------------------------------------------------------------------
# Helper
# ----------------------------------------------------------------------------
def apply_effect_in_hull(frame, hull, fx):
    """Terapkan efek hanya di dalam poligon (hull) - proses cuma di area bounding box."""
    h, w = frame.shape[:2]
    x, y, bw, bh = cv2.boundingRect(hull)
    x0, y0 = max(x, 0), max(y, 0)
    x1, y1 = min(x + bw, w), min(y + bh, h)
    if x1 - x0 < 4 or y1 - y0 < 4:
        return
    shifted = (hull - np.array([x0, y0])).astype(np.int32)
    mask = np.zeros((y1 - y0, x1 - x0), np.uint8)
    cv2.fillConvexPoly(mask, shifted, 255)
    roi = frame[y0:y1, x0:x1]
    processed = fx(roi)
    sel = mask > 0
    roi[sel] = processed[sel]


def extract_hands(results, w, h):
    """Return (pts[4x2], hand_size) kalau 2 tangan terdeteksi, selain itu None."""
    if not results.multi_hand_landmarks or len(results.multi_hand_landmarks) != 2:
        return None
    hands = []
    for hand in results.multi_hand_landmarks:
        lm = np.array([[p.x * w, p.y * h] for p in hand.landmark], dtype=np.float32)
        hands.append(lm)
    hands.sort(key=lambda lm: lm[WRIST][0])  # kiri layar -> kanan layar
    a, b = hands
    pts = np.array([a[THUMB_TIP], a[INDEX_TIP], b[INDEX_TIP], b[THUMB_TIP]], dtype=np.float32)
    size = (np.linalg.norm(a[WRIST] - a[MIDDLE_MCP]) + np.linalg.norm(b[WRIST] - b[MIDDLE_MCP])) / 2
    return pts, float(size)


def max_spread(pts):
    return max(np.linalg.norm(p - q) for p, q in combinations(pts, 2))


def draw_hud(frame, effect_name, fullscreen, merged, hands_ok):
    mode = "FULLSCREEN" if fullscreen else "SEGI EMPAT"
    color = (0, 255, 255) if fullscreen else (0, 255, 0)
    cv2.putText(frame, f"Efek: {effect_name}  |  Mode: {mode}", (12, 28),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2, cv2.LINE_AA)
    if not hands_ok:
        cv2.putText(frame, "Tunjukkan kedua tangan", (12, 56),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (80, 80, 255), 2, cv2.LINE_AA)
    elif merged:
        cv2.putText(frame, "Buka tangan untuk ganti efek", (12, 56),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 200, 0), 2, cv2.LINE_AA)


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cam", type=int, default=0, help="index kamera (default 0)")
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    args = parser.parse_args()

    cap = cv2.VideoCapture(args.cam)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)
    if not cap.isOpened():
        raise SystemExit("Kamera tidak bisa dibuka. Coba ganti --cam 1")

    hands_model = mp.solutions.hands.Hands(
        max_num_hands=2,
        model_complexity=1,
        min_detection_confidence=0.6,
        min_tracking_confidence=0.6,
    )

    effect_idx = 0
    fullscreen = False
    armed_return = False       # sudah boleh kembali ke mode segi empat?
    merged = False
    prev_pts = None
    size_hist = deque()        # (waktu, ukuran tangan)
    last_throw = 0.0
    lost_since = None

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frame = cv2.flip(frame, 1)  # mirror
        h, w = frame.shape[:2]
        now = time.time()

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False
        results = hands_model.process(rgb)
        data = extract_hands(results, w, h)
        hands_ok = data is not None

        if hands_ok:
            pts, size = data
            # smoothing biar kotak nggak gemetar
            prev_pts = pts if prev_pts is None else SMOOTH * pts + (1 - SMOOTH) * prev_pts
            pts = prev_pts
            lost_since = None

            # --- Gestur: menyatu lalu membuka -> ganti efek ---
            spread = max_spread(pts)
            if not merged and spread < MERGE_RATIO * size:
                merged = True
            elif merged and spread > OPEN_RATIO * size:
                merged = False
                effect_idx = (effect_idx + 1) % len(EFFECTS)

            # --- Gestur: lempar ke kamera -> efek fullscreen ---
            size_hist.append((now, size))
            while size_hist and now - size_hist[0][0] > THROW_WINDOW:
                size_hist.popleft()
            if (not fullscreen and not merged and len(size_hist) >= 3
                    and now - last_throw > THROW_COOLDOWN
                    and size / size_hist[0][1] > THROW_RATIO):
                fullscreen = True
                armed_return = False
                last_throw = now
                size_hist.clear()

            # --- Segi empat ke-track lagi setelah hilang -> balik ke segi empat ---
            if fullscreen and armed_return:
                fullscreen = False
                armed_return = False
                last_throw = now
                size_hist.clear()
        else:
            prev_pts = None
            merged = False
            size_hist.clear()
            if lost_since is None:
                lost_since = now
            if fullscreen and now - lost_since > REARM_LOST_TIME:
                armed_return = True

        name, fx = EFFECTS[effect_idx]

        # --- Render ---
        if fullscreen:
            frame = fx(frame)
        elif hands_ok:
            hull = cv2.convexHull(prev_pts.astype(np.int32)).reshape(-1, 2)
            if len(hull) >= 3:
                apply_effect_in_hull(frame, hull, fx)
                cv2.polylines(frame, [hull], True, (255, 255, 255), 2, cv2.LINE_AA)
            for p in prev_pts:
                cv2.circle(frame, tuple(int(v) for v in p), 6, (0, 255, 255), -1, cv2.LINE_AA)

        draw_hud(frame, name, fullscreen, merged, hands_ok)
        cv2.imshow("Hand FX", frame)

        key = cv2.waitKey(1) & 0xFF
        if key in (27, ord("q")):
            break
        elif key == ord("n"):
            effect_idx = (effect_idx + 1) % len(EFFECTS)
        elif key == ord("f"):
            fullscreen = not fullscreen
            armed_return = False

    cap.release()
    hands_model.close()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()