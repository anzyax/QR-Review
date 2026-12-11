#!/usr/bin/env python3
"""
Generator kartu QR Review dengan Background Template Canva (50 x 85 mm).
"""

import argparse
import csv
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlparse

import qrcode
from PIL import Image, ImageDraw, ImageFont
from qrcode.constants import ERROR_CORRECT_M

# ----------------------------------------------------------------------------
# Pengaturan
# ----------------------------------------------------------------------------
DPI = 300
CARD_W_MM = 50
CARD_H_MM = 85
SHEET_SAFE_MARGIN_MM = 5
SHEET_GAP_MM = 2

COLOR_WHITE = (255, 255, 255)
COLOR_INK = (17, 17, 17)

# Path gambar template dari Canva
TEMPLATE_PATH = Path(__file__).resolve().parent / "template.png"

# Pengaturan Posisi & Ukuran QR di atas Template (dalam rasio 0.0 - 1.0)
QR_CENTER_X_RATIO = 0.50   # 0.50 = tepat di tengah kiri-kanan
QR_CENTER_Y_RATIO = 0.56   # 0.56 = sedikit di bawah tengah atas-bawah (sesuaikan dengan kotak putihmu)
QR_SIZE_RATIO = 0.65       # Lebar QR = 65% dari lebar kartu (~32.5 mm)

# Pengaturan Nama Usaha Otomatis (Ubah ke False jika nama warung sudah ditulis di Canva)
DRAW_NAME = True
NAME_CENTER_Y_RATIO = 0.92 # Posisi teks nama warung di bagian bawah (92% dari atas)

ALLOWED_HOSTS = {
    "maps.app.goo.gl", "goo.gl", "g.page", "g.co",
    "google.com", "www.google.com", "maps.google.com", "search.google.com",
    "google.co.id", "www.google.co.id",
}

MM = DPI / 25.4
CARD_W = round(CARD_W_MM * MM)   # 591 px
CARD_H = round(CARD_H_MM * MM)   # 1004 px
SCALE = MM / 8

def u(x):
    return round(x * SCALE)

# ----------------------------------------------------------------------------
# Font
# ----------------------------------------------------------------------------
_FONT_DIR = Path(__file__).resolve().parent / "fonts"
_BOLD = [
    _FONT_DIR / "Roboto-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]

def _first_existing(paths):
    for p in paths:
        if Path(p).exists():
            return str(p)
    return None

_BOLD_PATH = _first_existing(_BOLD)

def get_font(size_px):
    size_px = max(1, int(size_px))
    if _BOLD_PATH:
        return ImageFont.truetype(_BOLD_PATH, size_px)
    try:
        return ImageFont.load_default(size_px)
    except TypeError:
        return ImageFont.load_default()

def fit_font(text, size_px, max_w_px, min_size_px=10):
    size = size_px
    font = get_font(size)
    while font.getlength(text) > max_w_px and size > min_size_px:
        size -= 1
        font = get_font(size)
    return font

# ----------------------------------------------------------------------------
# QR
# ----------------------------------------------------------------------------
def make_matrix(url):
    qr = qrcode.QRCode(error_correction=ERROR_CORRECT_M, border=0)
    qr.add_data(url)
    qr.make(fit=True)
    return qr.get_matrix()

def draw_qr(card, matrix, cx, cy, target_px):
    """Gambar QR tajam + quiet zone putih tipis di sekeliling modul."""
    n = len(matrix)
    mod = max(1, target_px // n)
    size = mod * n
    x0 = cx - size // 2
    y0 = cy - size // 2
    d = ImageDraw.Draw(card)

    # Tambahkan alas putih tipis (padding 1 modul) supaya QR tetap mudah discan
    # meskipun posisinya sedikit menyentuh pinggiran desain
    pad = mod
    d.rectangle((x0 - pad, y0 - pad, x0 + size + pad, y0 + size + pad), fill=COLOR_WHITE)

    for r, row in enumerate(matrix):
        for c, filled in enumerate(row):
            if filled:
                d.rectangle(
                    (x0 + c * mod, y0 + r * mod,
                     x0 + (c + 1) * mod - 1, y0 + (r + 1) * mod - 1),
                    fill=COLOR_INK,
                )
    return mod

# ----------------------------------------------------------------------------
# Render satu kartu menggunakan Template
# ----------------------------------------------------------------------------
def render_card(name, url):
    if not TEMPLATE_PATH.exists():
        sys.exit(f"File template tidak ditemukan di: {TEMPLATE_PATH}\n"
                 "Pastikan kamu sudah menyimpan desain Canva sebagai 'template.png' di folder yang sama.")

    # Buka template dan sesuaikan ukurannya ke 591 x 1004 px (300 DPI)
    bg = Image.open(TEMPLATE_PATH).convert("RGBA")
    if bg.size != (CARD_W, CARD_H):
        bg = bg.resize((CARD_W, CARD_H), Image.LANCZOS)

    # Gabungkan ke kanvas putih (aman jika PNG dari Canva punya area transparan)
    card = Image.new("RGB", (CARD_W, CARD_H), COLOR_WHITE)
    card.paste(bg, (0, 0), bg)

    # Gambar QR Code sesuai koordinat rasio
    qr_cx = int(CARD_W * QR_CENTER_X_RATIO)
    qr_cy = int(CARD_H * QR_CENTER_Y_RATIO)
    qr_target = int(CARD_W * QR_SIZE_RATIO)
    module_px = draw_qr(card, make_matrix(url), qr_cx, qr_cy, qr_target)

    # Gambar Nama Usaha (opsional, biar 1 template bisa dipakai untuk puluhan warung berbeda)
    if DRAW_NAME:
        d = ImageDraw.Draw(card)
        f = fit_font(name, u(22), int(CARD_W * 0.85))
        d.text((CARD_W // 2, int(CARD_H * NAME_CENTER_Y_RATIO)), name, font=f, fill=COLOR_INK, anchor="mm")

    return card, module_px

# ----------------------------------------------------------------------------
# Validasi, Lembar A4, & Utilitas (tetap sama seperti sebelumnya)
# ----------------------------------------------------------------------------
def check_link(url):
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        return "link harus diawali https://", None
    host = parsed.netloc.lower()
    if host not in ALLOWED_HOSTS:
        return f"domain '{host}' bukan domain Google/Google Maps", None
    if "writereview" not in url and "/review" not in url:
        return None, (
            "link ini mungkin hanya membuka halaman tempat, bukan langsung kotak ulasan."
        )
    return None, None

def build_sheets(cards, out_dir):
    a4_w, a4_h = round(210 * MM), round(297 * MM)
    safe = round(SHEET_SAFE_MARGIN_MM * MM)
    gap = round(SHEET_GAP_MM * MM)
    cols = max(1, (a4_w - 2 * safe + gap) // (CARD_W + gap))
    rows = max(1, (a4_h - 2 * safe + gap) // (CARD_H + gap))
    per_page = cols * rows
    grid_w = cols * CARD_W + (cols - 1) * gap
    grid_h = rows * CARD_H + (rows - 1) * gap
    x0 = (a4_w - grid_w) // 2
    y0 = (a4_h - grid_h) // 2

    paths = []
    for page_no, start in enumerate(range(0, len(cards), per_page), start=1):
        page = Image.new("RGB", (a4_w, a4_h), COLOR_WHITE)
        d = ImageDraw.Draw(page)
        for j, card in enumerate(cards[start:start + per_page]):
            r, c = divmod(j, cols)
            x = x0 + c * (CARD_W + gap)
            y = y0 + r * (CARD_H + gap)
            page.paste(card, (x, y))
            d.rectangle((x, y, x + CARD_W - 1, y + CARD_H - 1),
                        outline=(190, 190, 190), width=1)
        path = out_dir / f"lembar_A4_{page_no}.pdf"
        page.save(path, "PDF", resolution=float(DPI))
        paths.append(path)
    return paths, per_page

def verify_scan(path, url):
    try:
        import cv2
    except ImportError:
        return None
    img = cv2.imread(str(path))
    if img is None:
        return False
    value, _, _ = cv2.QRCodeDetector().detectAndDecode(img)
    return value == url

def slugify(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text or "usaha"

def read_rows(csv_path):
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            sys.exit("CSV kosong.")
        reader.fieldnames = [h.strip().lower() for h in reader.fieldnames]
        missing = {"nama_usaha", "link"} - set(reader.fieldnames)
        if missing:
            sys.exit(f"Kolom wajib tidak ada di CSV: {', '.join(sorted(missing))}")
        return list(reader)

def main():
    ap = argparse.ArgumentParser(description="Generator kartu QR Review 50x85 mm")
    ap.add_argument("csv", help="file CSV: nama_usaha, link, jumlah (opsional)")
    ap.add_argument("--out", default="output", help="folder hasil (default: output)")
    args = ap.parse_args()

    out_dir = Path(args.out)
    png_dir = out_dir / "png"
    png_dir.mkdir(parents=True, exist_ok=True)

    cards = []
    used_slugs = set()
    ok_count = 0
    for line_no, row in enumerate(read_rows(args.csv), start=2):
        name = (row.get("nama_usaha") or "").strip()
        url = (row.get("link") or "").strip()
        if not name or not url:
            print(f"[baris {line_no}] dilewati: nama_usaha atau link kosong")
            continue
        error, warning = check_link(url)
        if error:
            print(f"[baris {line_no}] {name}: dilewati, {error}")
            continue
        if warning:
            print(f"[baris {line_no}] {name}: PERINGATAN, {warning}")
        try:
            copies = int((row.get("jumlah") or "1").strip() or 1)
        except ValueError:
            copies = 1
        copies = max(1, copies)

        card, module_px = render_card(name, url)
        if module_px < 6:
            print(f"[baris {line_no}] {name}: PERINGATAN, QR terlalu padat ({module_px}px).")

        slug = slugify(name)
        base, i = slug, 2
        while slug in used_slugs:
            slug = f"{base}-{i}"
            i += 1
        used_slugs.add(slug)

        png_path = png_dir / f"{slug}.png"
        card.save(png_path, dpi=(DPI, DPI))
        cards.extend([card] * copies)
        ok_count += 1

        scan = verify_scan(png_path, url)
        status = "tidak dicek" if scan is None else ("scan OK" if scan else "SCAN GAGAL")
        print(f"[ok] {name} -> {png_path.name} x{copies}, {status}")

    if not cards:
        sys.exit("Tidak ada kartu yang berhasil dibuat.")

    pdfs, per_page = build_sheets(cards, out_dir)
    print(f"\n{ok_count} usaha, {len(cards)} kartu, {per_page} kartu per lembar A4.")
    for p in pdfs:
        print(f"  {p}")

if __name__ == "__main__":
    main()