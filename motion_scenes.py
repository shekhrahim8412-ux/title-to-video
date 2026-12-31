"""Pure 24fps minimalist 2D flat-vector motion-graphics engine (1280x720).

Zero stock photos, zero Pixabay, zero static slides.
Supports 5 articulated creatures (sperm_whale, great_white_shark, saltwater_crocodile,
orca, giant_squid) + generic blueprint visuals across 10 cinematic templates:
  encounter_wave, scale_comparison, xray_anatomy, stat_counter, bar_compare,
  incident_timeline, habitat_radar, survival_checklist, depth_pressure, ship_incident.
"""
import math
import os
import random
import re
import subprocess
import textwrap
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import creature_rigs as rigs

W, H, FPS = 1280, 720, 24

FONT_BOLD_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
]
FONT_REG_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
]

_font_cache = {}


def _pick(paths):
    for p in paths:
        if os.path.exists(p):
            return p
    return None


FONT_BOLD = _pick(FONT_BOLD_CANDIDATES)
FONT_REG = _pick(FONT_REG_CANDIDATES)

ALL_TEMPLATES = {
    "encounter_wave",
    "scale_comparison",
    "xray_anatomy",
    "stat_counter",
    "bar_compare",
    "incident_timeline",
    "habitat_radar",
    "survival_checklist",
    "depth_pressure",
    "ship_incident",
}

# Approximate stylized continent polygons (normalized 0..1 inside map box)
WORLD_CONTINENTS = [
    [(0.06, 0.16), (0.28, 0.14), (0.31, 0.28), (0.24, 0.42), (0.20, 0.48), (0.14, 0.42), (0.08, 0.28)],  # N America
    [(0.23, 0.50), (0.32, 0.52), (0.34, 0.68), (0.28, 0.88), (0.24, 0.84), (0.21, 0.62)],  # S America
    [(0.44, 0.16), (0.58, 0.14), (0.60, 0.28), (0.50, 0.34), (0.43, 0.30)],  # Europe
    [(0.44, 0.35), (0.58, 0.35), (0.62, 0.54), (0.55, 0.78), (0.48, 0.72), (0.43, 0.50)],  # Africa
    [(0.59, 0.16), (0.88, 0.18), (0.90, 0.38), (0.78, 0.50), (0.66, 0.46), (0.60, 0.34)],  # Asia
    [(0.78, 0.60), (0.90, 0.60), (0.91, 0.74), (0.82, 0.76), (0.77, 0.68)],  # Australia
    [(0.22, 0.92), (0.78, 0.92), (0.82, 0.98), (0.18, 0.98)],  # Antarctica
]

REGION_COORDS = {
    "north_atlantic": (0.36, 0.32),
    "south_atlantic": (0.38, 0.66),
    "atlantic": (0.37, 0.48),
    "north_pacific": (0.14, 0.38),
    "south_pacific": (0.12, 0.68),
    "pacific": (0.92, 0.48),
    "indian_ocean": (0.68, 0.64),
    "australia": (0.83, 0.64),
    "tropics": (0.52, 0.48),
    "southeast_asia": (0.79, 0.50),
    "arctic": (0.50, 0.10),
    "antarctica": (0.50, 0.88),
    "mediterranean": (0.51, 0.34),
    "north_america": (0.18, 0.30),
    "south_america": (0.27, 0.66),
    "africa": (0.52, 0.52),
    "europe": (0.51, 0.24),
    "asia": (0.74, 0.32),
    "global": (0.50, 0.48),
}


def get_font(size, bold=True):
    key = (size, bold)
    if key not in _font_cache:
        p = FONT_BOLD if bold else FONT_REG
        try:
            _font_cache[key] = ImageFont.truetype(p, size) if p else ImageFont.load_default(size)
        except OSError:
            _font_cache[key] = ImageFont.load_default(size)
    return _font_cache[key]


def ease_out(x):
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def ease_in_out(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def make_theme(subject="sperm_whale", deep_dark=False):
    if subject == "saltwater_crocodile":
        if deep_dark:
            return {"top": (8, 30, 26), "mid": (4, 16, 15), "bot": (2, 7, 7), "glow": (52, 198, 162), "accent": (78, 240, 190), "warm": (244, 190, 78)}
        return {"top": (16, 58, 48), "mid": (8, 30, 26), "bot": (3, 12, 11), "glow": (62, 200, 160), "accent": (88, 242, 192), "warm": (244, 190, 78)}
    if subject == "giant_squid":
        if deep_dark:
            return {"top": (14, 20, 36), "mid": (6, 10, 22), "bot": (2, 4, 10), "glow": (180, 92, 118), "accent": (56, 232, 255), "warm": (232, 122, 146)}
        return {"top": (24, 34, 56), "mid": (10, 18, 34), "bot": (3, 7, 16), "glow": (110, 150, 210), "accent": (56, 232, 255), "warm": (232, 122, 146)}
    if deep_dark:
        return {"top": (4, 24, 34), "mid": (2, 13, 22), "bot": (1, 5, 10), "glow": (48, 178, 198), "accent": (56, 232, 255), "warm": (244, 190, 78)}
    return {"top": (12, 58, 72), "mid": (5, 28, 42), "bot": (2, 10, 18), "glow": (48, 178, 198), "accent": (56, 232, 255), "warm": (244, 190, 78)}


def make_bg(theme):
    img = Image.new("RGB", (W, H), theme["bot"])
    d = ImageDraw.Draw(img)
    top, mid, bot = theme["top"], theme["mid"], theme["bot"]
    for y in range(H):
        f = y / max(1, H - 1)
        if f < 0.45:
            u = f / 0.45
            c = tuple(int(top[k] + (mid[k] - top[k]) * u) for k in range(3))
        else:
            u = (f - 0.45) / 0.55
            c = tuple(int(mid[k] + (bot[k] - mid[k]) * u) for k in range(3))
        d.line((0, y, W, y), fill=c)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow, "RGBA")
    cx, cy = int(W * 0.48), -30
    gr, gg, gb = theme["glow"]
    for r, a in ((560, 26), (420, 24), (290, 20), (180, 16)):
        gd.ellipse((cx - r, cy - r * 0.65, cx + r, cy + r * 0.85), fill=(gr, gg, gb, a))
    glow = glow.filter(ImageFilter.GaussianBlur(28))
    return Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")


def make_particles(seed=7, count=58, theme=None):
    r = random.Random(seed)
    pts = []
    for _ in range(count):
        depth = r.uniform(0.35, 1.0)
        pts.append({
            "x": r.uniform(0, W), "y": r.uniform(0, H),
            "r": r.uniform(1.0, 2.7) * depth,
            "vx": r.uniform(-8, 8) * depth,
            "vy": r.uniform(-14, -4) * depth,
            "phase": r.uniform(0, math.tau),
            "alpha": int(r.uniform(55, 150) * depth),
            "tint": r.random() < 0.62,
        })
    return pts


def draw_volumetric_rays(base_rgba, t, theme, intensity=1.0):
    rays = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(rays, "RGBA")
    ac = theme["accent"]
    specs = [(0.14, 0.08, 0.24, 0.04, 24), (0.32, 0.11, 0.46, 0.05, 34), (0.50, 0.13, 0.68, 0.06, 36), (0.68, 0.09, 0.84, 0.04, 24), (0.84, 0.07, 0.96, 0.03, 18)]
    for k, (x_top, w_top, x_bot, w_bot, base_a) in enumerate(specs):
        sway = math.sin(t * 0.45 + k * 1.3) * 28
        xt, wt = int(W * x_top + sway * 0.35), int(W * w_top)
        xb, wb = int(W * x_bot + sway), int(W * w_bot)
        al = max(6, int(base_a * intensity * (0.85 + 0.15 * math.sin(t * 0.7 + k))))
        d.polygon([(xt - wt // 2, 0), (xt + wt // 2, 0), (xb + wb, H), (xb - wb, H)], fill=(ac[0], ac[1], ac[2], al))
    return Image.alpha_composite(base_rgba, rays.filter(ImageFilter.GaussianBlur(18)))


def draw_particles(rgba, particles, theme, t):
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov, "RGBA")
    ac = theme["accent"]
    for p in particles:
        x = (p["x"] + t * p["vx"] + math.sin(t * 0.7 + p["phase"]) * 8) % W
        y = (p["y"] + t * p["vy"]) % H
        pulse = 0.72 + 0.28 * math.sin(t * 1.8 + p["phase"])
        al = int(p["alpha"] * pulse)
        col = (min(255, ac[0] + 60), min(255, ac[1] + 20), 255, al) if p["tint"] else (235, 250, 255, al)
        r = p["r"]
        d.ellipse((x - r, y - r, x + r, y + r), fill=col)
    return Image.alpha_composite(rgba, ov)


def draw_surface(rgba, theme, t):
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov, "RGBA")
    pts = [(0, 0)]
    for x in range(0, W + 40, 40):
        pts.append((x, 18 + math.sin(x * 0.012 + t * 1.4) * 7 + math.cos(x * 0.025 - t * 0.9) * 3))
    pts.append((W, 0))
    ac = theme["accent"]
    d.polygon(pts, fill=(ac[0], ac[1], ac[2], 46))
    d.line(pts[1:-1], fill=(215, 252, 255, 92), width=2)
    rgba.alpha_composite(ov)


def draw_blueprint_grid(rgba, theme, alpha=22):
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov, "RGBA")
    ac = theme["accent"]
    for gx in range(0, W, 64):
        d.line((gx, 0, gx, H), fill=(ac[0], ac[1], ac[2], alpha), width=1)
    for gy in range(0, H, 64):
        d.line((0, gy, W, gy), fill=(ac[0], ac[1], ac[2], alpha), width=1)
    rgba.alpha_composite(ov)


def draw_creature(canvas, body, tail, has_tail, x, y, t, scale=1.0, subject="sperm_whale"):
    if abs(scale - 1.0) > 0.01:
        wb = body.resize((int(body.width * scale), int(body.height * scale)), Image.BILINEAR)
        wt = tail.resize((int(tail.width * scale), int(tail.height * scale)), Image.BILINEAR) if (has_tail and tail) else None
    else:
        wb, wt = body, tail
    if has_tail and wt is not None:
        end_x, cy_ratio, overlap = rigs.TAIL_JOINTS.get(subject, (746, 0.50, 12))
        sway_deg = math.sin(t * 1.85) * 10.0
        # Rotate around the left-edge spine pivot so the joint never detaches
        tail_rot = wt.rotate(sway_deg, resample=Image.BICUBIC, expand=True)
        # On original 180x180 tail canvas, joint sits at (8, 90) -> vector from center is (-82, 0)
        rad = math.radians(-sway_deg)
        dx_piv = -82.0 * scale * math.cos(rad)
        dy_piv = -82.0 * scale * math.sin(rad)
        joint_x = x + (end_x - overlap) * scale
        joint_y = y + wb.height * cy_ratio
        tx = int(joint_x - (tail_rot.width * 0.5 + dx_piv))
        ty = int(joint_y - (tail_rot.height * 0.5 + dy_piv))
        canvas.alpha_composite(tail_rot, (max(-450, min(W + 450, tx)), max(-450, min(H + 450, ty))))
    canvas.alpha_composite(wb, (int(x), int(y)))


def draw_wave_burst(canvas, ox, oy, t, burst_t, theme, callout, sub):
    dt = t - burst_t
    if dt < 0:
        return
    ac = theme["accent"]
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sharp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd, sd = ImageDraw.Draw(glow, "RGBA"), ImageDraw.Draw(sharp, "RGBA")
    for k in range(5):
        age = dt - k * 0.40
        if age <= 0:
            continue
        prog = (age % 2.5) / 2.5
        rad = 38 + ease_out(prog) * 480
        al = max(0.0, (1.0 - prog) ** 1.2)
        bbox = (ox - rad, oy - rad * 0.85, ox + rad, oy + rad * 0.85)
        gd.arc(bbox, start=128, end=232, fill=(ac[0], ac[1], ac[2], int(205 * al)), width=14)
        sd.arc(bbox, start=128, end=232, fill=(235, 253, 255, int(250 * al)), width=3)
    sp = min(1.0, dt / 1.15)
    if dt < 3.8:
        fade = max(0.0, 1.0 - max(0.0, dt - 1.2) / 2.6)
        for ang_deg, lb in ((-28, 195), (-14, 275), (0, 325), (14, 265), (28, 185)):
            ang = math.radians(180 + ang_deg)
            perp = ang + math.pi / 2
            r0 = 26 + sp * 70
            r1 = r0 + lb * (0.35 + 0.65 * ease_out(sp))
            hw = 4.2
            p0a = (ox + math.cos(ang) * r0 + math.cos(perp) * hw, oy + math.sin(ang) * r0 + math.sin(perp) * hw)
            p0b = (ox + math.cos(ang) * r0 - math.cos(perp) * hw, oy + math.sin(ang) * r0 - math.sin(perp) * hw)
            p1 = (ox + math.cos(ang) * r1, oy + math.sin(ang) * r1)
            gd.polygon([p0a, p1, p0b], fill=(ac[0], ac[1], ac[2], int(195 * fade)))
            sd.line(((ox + math.cos(ang) * r0, oy + math.sin(ang) * r0), p1), fill=(242, 254, 255, int(235 * fade)), width=2)
    if dt < 0.85:
        fl = (1.0 - dt / 0.85) ** 2
        rr = int(32 + dt * 115)
        gd.ellipse((ox - rr, oy - rr, ox + rr, oy + rr), fill=(195, 252, 255, int(205 * fl)))
    canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(8)))
    canvas.alpha_composite(sharp)

    if callout and dt > 0.30:
        la = ease_out((dt - 0.30) / 0.60)
        lx, ly = int(max(220, min(W - 220, ox - 95))), 146
        tx, ty = int(ox - 52), int(oy - 62)
        bar_y = ly + 42
        d = ImageDraw.Draw(canvas, "RGBA")
        d.ellipse((tx - 5, ty - 5, tx + 5, ty + 5), fill=(ac[0], ac[1], ac[2], int(255 * la)))
        d.line((tx, ty, tx + (lx - tx) * la, ty + (bar_y - ty) * la), fill=(205, 248, 255, int(225 * la)), width=2)
        if la > 0.35:
            ta = int(255 * min(1.0, (la - 0.35) / 0.65))
            pw = max(290, int(len(callout) * 25) + 56)
            d.rounded_rectangle((lx - pw // 2, ly - 48, lx + pw // 2, bar_y), radius=10, fill=(3, 18, 28, int(210 * ta / 255)), outline=(ac[0], ac[1], ac[2], int(175 * ta / 255)), width=2)
            d.text((lx, ly - 10), callout.upper()[:24], font=get_font(35), fill=(248, 253, 255, ta), anchor="ms")
            if sub:
                d.text((lx, ly + 22), sub.upper()[:36], font=get_font(15, bold=False), fill=(168, 228, 240, ta), anchor="ms")


def draw_bubbles(canvas, ox, oy, t, burst_t):
    d = ImageDraw.Draw(canvas, "RGBA")
    r = random.Random(2026)
    count = 32 if t >= burst_t else 16
    for k in range(count):
        period = r.uniform(1.6, 3.0)
        age = (t + k * 0.14) % period
        prog = age / period
        bx = ox + math.sin(age * 4.2 + k) * (8 + prog * 18) + (prog * r.uniform(-20, 18))
        by = oy - prog * (210 + r.uniform(-30, 50))
        if 0 <= by <= H:
            rad = (3.0 + r.uniform(0, 5.5)) * (0.55 + 0.7 * prog)
            al = int(190 * (1.0 - prog * 0.75))
            d.ellipse((bx - rad, by - rad, bx + rad, by + rad), outline=(195, 245, 255, al), width=2, fill=(100, 210, 235, al // 4))


def parse_number_for_counter(text):
    m = re.search(r"([0-9][0-9,\.]*)", str(text or ""))
    if not m:
        return None, "", str(text or "")
    raw = m.group(1)
    try:
        val = float(raw.replace(",", ""))
    except ValueError:
        return None, "", str(text or "")
    is_float = "." in raw
    prefix = str(text)[: m.start()].strip()
    suffix = str(text)[m.end() :].strip()
    return val, ("float" if is_float else "int"), (prefix, suffix)


# ---------------------------------------------------------------------------
# All 10 Studio-Grade 24fps Motion-Graphics Scene Templates
# ---------------------------------------------------------------------------

def make_scene_renderer(template, scene, subject="sperm_whale"):
    tpl = (template or "stat_counter").lower().strip()
    subj = (subject or scene.get("subject") or "sperm_whale").lower().strip()
    if subj not in rigs.ALL_SUBJECTS:
        subj = "generic"

    callout = str(scene.get("callout_label") or scene.get("on_screen_text") or "").strip()
    sub = str(scene.get("sub_label") or scene.get("chapter_label") or "").strip()
    items = scene.get("items") or []
    regions = scene.get("regions") or []
    seed = int(scene.get("scene_number") or 1) * 37 + 11

    theme_light = make_theme(subj, deep_dark=False)
    theme_dark = make_theme(subj, deep_dark=True)
    particles = make_particles(seed=seed, count=60, theme=theme_light)

    # 1. ENCOUNTER WAVE (diver + articulated predator + glowing wave burst + callout)
    if tpl == "encounter_wave" and subj != "generic":
        bg = make_bg(theme_light)
        body, tail, has_tail = rigs.get_creature_sprites(subj, xray=False)
        diver = rigs.get_scuba_diver()

        def render(t, dur):
            burst_t = min(2.3, dur * 0.30)
            frame = draw_volumetric_rays(bg.copy().convert("RGBA"), t, theme_light, 1.0)
            draw_surface(frame, theme_light, t)
            frame = draw_particles(frame, particles, theme_light, t)

            glide = ease_out(min(1.0, t / max(1.8, burst_t + 0.6)))
            wx = W + 60 - glide * 860 + math.sin(t * 0.9) * 6
            wy = 248 + math.sin(t * 0.85) * 14
            draw_creature(frame, body, tail, has_tail, wx, wy, t, scale=0.82, subject=subj)

            recoil_raw = max(0.0, t - burst_t)
            recoil = ease_out(min(1.0, recoil_raw / 0.55)) * math.exp(-recoil_raw * 0.38) * 1.15 + (0.26 * ease_out(min(1.0, recoil_raw / 1.4)))
            dx, dy = 112 - recoil * 34, 294 + math.sin(t * 1.35) * 10
            div_rot = diver.rotate(recoil * 11.0 + math.sin(t * 1.1) * 2.5, resample=Image.BICUBIC, expand=True)
            frame.alpha_composite(div_rot, (int(dx), int(dy - (div_rot.height - diver.height) * 0.5)))
            draw_bubbles(frame, dx + 148, dy + 32, t, burst_t)
            draw_wave_burst(frame, wx + 18, wy + 110, t, burst_t, theme_light, callout, sub)

            if 0.0 <= recoil_raw < 0.32:
                amp = int((1.0 - recoil_raw / 0.32) * 5)
                frame = frame.transform(frame.size, Image.AFFINE, (1, 0, int(math.sin(recoil_raw * 85) * amp), 0, 1, int(math.cos(recoil_raw * 72) * amp * 0.7)))
            return frame.convert("RGB")

        return render

    # 2. SCALE COMPARISON (exact creature rig vs 1.8m diver + glowing ruler)
    if tpl == "scale_comparison" and subj != "generic":
        bg = make_bg(theme_light)
        body, tail, has_tail = rigs.get_creature_sprites(subj, xray=False)
        diver = rigs.get_scuba_diver()

        def render(t, dur):
            frame = draw_volumetric_rays(bg.copy().convert("RGBA"), t, theme_light, 0.65)
            frame = draw_particles(frame, particles, theme_light, t)
            draw_blueprint_grid(frame, theme_light, alpha=22)
            prog = ease_out(t / 1.4)
            wx = 290 + (1 - prog) * 120
            draw_creature(frame, body, tail, has_tail, wx, 222 + math.sin(t * 0.8) * 6, t, scale=0.86, subject=subj)
            tiny_div = diver.resize((90, 52), Image.BICUBIC)
            frame.alpha_composite(tiny_div, (132, 330 + int(math.sin(t * 1.4) * 5)))
            ac = theme_light["accent"]
            dd = ImageDraw.Draw(frame, "RGBA")
            rx0, rx1 = int(wx + 20), int(wx + 20 + 760 * prog)
            dd.line((rx0, 495, rx1, 495), fill=ac + (230,), width=3)
            dd.line((rx0, 482, rx0, 508), fill=ac + (230,), width=3)
            if prog > 0.85:
                dd.line((rx1, 482, rx1, 508), fill=ac + (230,), width=3)
            dd.text((176, 410), "1.8 m", font=get_font(20), fill=(245, 252, 255, int(240 * prog)), anchor="ms")
            dd.text(((rx0 + rx1) // 2, 476), (callout or "APEX SCALE").upper()[:26], font=get_font(28), fill=(245, 252, 255, int(255 * prog)), anchor="ms")
            if sub:
                dd.text(((rx0 + rx1) // 2, 526), sub.upper()[:42], font=get_font(16, bold=False), fill=(158, 224, 238, int(225 * prog)), anchor="ms")
            return frame.convert("RGB")

        return render

    # 3. X-RAY ANATOMY (cyan X-ray cutaway + animated scanline sweep + callouts)
    if tpl == "xray_anatomy" and subj != "generic":
        bg = make_bg(theme_dark)
        body_x, tail_x, has_tail = rigs.get_creature_sprites(subj, xray=True)
        xray_anchor_map = {
            "sperm_whale": [(385, 305, 225, 170, 200), (522, 318, 620, 170, 200), (685, 360, 865, 505, 474)],
            "great_white_shark": [(318, 355, 225, 170, 200), (492, 344, 620, 170, 200), (675, 362, 865, 505, 474)],
            "saltwater_crocodile": [(346, 372, 225, 170, 200), (474, 356, 620, 170, 200), (685, 368, 865, 505, 474)],
            "orca": [(338, 352, 225, 170, 200), (440, 344, 620, 170, 200), (660, 362, 865, 505, 474)],
            "giant_squid": [(272, 280, 225, 170, 200), (554, 354, 620, 170, 200), (775, 360, 865, 505, 474)],
        }

        def render(t, dur):
            frame = draw_volumetric_rays(bg.copy().convert("RGBA"), t, theme_dark, 0.45)
            frame = draw_particles(frame, particles, theme_dark, t)
            draw_blueprint_grid(frame, theme_dark, alpha=22)
            wx, wy = 240, 215 + math.sin(t * 0.9) * 8
            draw_creature(frame, body_x, tail_x, has_tail, wx, wy, t, scale=0.96, subject=subj)
            scan_x = int(200 + ((t * 145) % 860))
            sg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(sg, "RGBA").line((scan_x, 150, scan_x, 540), fill=(56, 238, 255, 165), width=4)
            frame.alpha_composite(sg.filter(ImageFilter.GaussianBlur(5)))
            ImageDraw.Draw(frame, "RGBA").line((scan_x, 150, scan_x, 540), fill=(220, 252, 255, 220), width=1)
            pts = items[:3] if items else [
                {"label": callout or "PRIMARY WEAPON", "note": sub or "Key adaptation"},
                {"label": "SENSORY CORE", "note": "Built for low light"},
                {"label": "MUSCLE MASS", "note": "Explosive acceleration"},
            ]
            anchors = xray_anchor_map.get(subj, xray_anchor_map["sperm_whale"])
            dd = ImageDraw.Draw(frame, "RGBA")
            for k, it in enumerate(pts):
                la = ease_out((t - 0.45 - k * 0.50) / 0.65)
                if la <= 0:
                    continue
                px, py, lx, ly, line_y = anchors[k]
                dd.ellipse((px - 5, py - 5, px + 5, py + 5), fill=(120, 245, 255, int(255 * la)))
                dd.line((px, py, px + (lx - px) * la, py + (line_y - py) * la), fill=(120, 245, 255, int(215 * la)), width=2)
                if la > 0.5:
                    ta = int(255 * (la - 0.5) * 2)
                    dd.line((lx - 110, line_y, lx + 110, line_y), fill=(56, 232, 255, int(195 * la)), width=2)
                    dd.text((lx, ly - 6), str(it.get("label", ""))[:22].upper(), font=get_font(20), fill=(245, 252, 255, ta), anchor="ms")
                    note = str(it.get("note", ""))[:30]
                    if note:
                        dd.text((lx, ly + 17), note, font=get_font(15, bold=False), fill=(132, 228, 242, ta), anchor="ms")
            return frame.convert("RGB")

        return render

    # 4. BAR COMPARE (Vox/Kurzgesagt animated horizontal comparison bars)
    if tpl == "bar_compare" and items:
        bg = make_bg(theme_dark)
        ac, warm = theme_dark["accent"], theme_dark["warm"]
        unit = str(scene.get("unit") or "").strip()

        def render(t, dur):
            frame = draw_volumetric_rays(bg.copy().convert("RGBA"), t, theme_dark, 0.45)
            frame = draw_particles(frame, particles, theme_dark, t)
            draw_blueprint_grid(frame, theme_dark, alpha=20)
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(ov, "RGBA")
            a = ease_out(t / 0.7)
            d.text((112, 146), (callout or "COMPARISON").upper()[:36], font=get_font(36), fill=(248, 252, 255, int(255 * a)), anchor="ls")
            if sub or unit:
                d.text((112, 178), (sub or f"MEASURED IN {unit}").upper()[:48], font=get_font(17, bold=False), fill=ac + (int(220 * a),), anchor="ls")
            parsed = []
            for it in items[:5]:
                v, _, _ = parse_number_for_counter(it.get("value") if it.get("value") is not None else it.get("note", "1"))
                parsed.append((str(it.get("label", ""))[:28], max(0.01, v if v is not None else 1.0), str(it.get("note") or it.get("value") or "")))
            top_v = max(p[1] for p in parsed) or 1.0
            row_h = min(84, 340 // max(1, len(parsed)))
            sy = 232
            max_bw = 740
            for k, (lbl, val, note) in enumerate(parsed):
                g = ease_out((t - 0.30 - k * 0.25) / 1.0)
                if g <= 0:
                    continue
                yy = sy + k * row_h
                bw = max(10, int(max_bw * (val / top_v) * g))
                col = warm if k == len(parsed) - 1 else ac
                d.text((112, yy), lbl, font=get_font(22), fill=(240, 248, 255, int(255 * g)), anchor="ls")
                d.rounded_rectangle((112, yy + 12, 112 + max_bw, yy + 38), radius=8, fill=(14, 38, 52, 190))
                d.rounded_rectangle((112, yy + 12, 112 + bw, yy + 38), radius=8, fill=col + (240,))
                d.text((112 + max_bw + 24, yy + 33), note[:18], font=get_font(22), fill=col + (int(255 * g),), anchor="ls")
            frame.alpha_composite(ov)
            return frame.convert("RGB")

        return render

    # 5. INCIDENT TIMELINE (animated horizontal connector + pulsing nodes + cards)
    if tpl == "incident_timeline" and items:
        bg = make_bg(theme_dark)
        ac, warm = theme_dark["accent"], theme_dark["warm"]

        def render(t, dur):
            frame = draw_volumetric_rays(bg.copy().convert("RGBA"), t, theme_dark, 0.40)
            frame = draw_particles(frame, particles, theme_dark, t)
            draw_blueprint_grid(frame, theme_dark, alpha=20)
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(ov, "RGBA")
            d.text((W // 2, 138), (callout or "DOCUMENTED TIMELINE").upper()[:36], font=get_font(34), fill=(248, 252, 255, 248), anchor="ms")
            y_line, x0, x1 = 365, 160, W - 160
            prog = ease_out(t / 1.2)
            d.line((x0, y_line, int(x0 + (x1 - x0) * prog), y_line), fill=ac + (225,), width=4)
            n = min(4, len(items))
            for k, it in enumerate(items[:n]):
                cx = int(x0 + (x1 - x0) * (k / max(1, n - 1))) if n > 1 else W // 2
                ga = ease_out((t - 0.35 - k * 0.30) / 0.55)
                if ga <= 0:
                    continue
                pulse = 10 + 6 * math.sin(t * 2.5 + k)
                d.ellipse((cx - pulse, y_line - pulse, cx + pulse, y_line + pulse), outline=warm + (int(120 * ga),), width=2)
                d.ellipse((cx - 10, y_line - 10, cx + 10, y_line + 10), fill=warm, outline=(255, 255, 255), width=2)
                up = k % 2 == 0
                by = y_line - 150 if up else y_line + 44
                d.line((cx, y_line, cx, by + (96 if up else 0)), fill=ac + (175,), width=2)
                d.rounded_rectangle((cx - 135, by, cx + 135, by + 102), radius=12, fill=(6, 20, 32, int(225 * ga)), outline=ac + (int(155 * ga),), width=2)
                d.text((cx, by + 26), str(it.get("label", ""))[:16].upper(), font=get_font(22), fill=warm + (int(255 * ga),), anchor="ms")
                yy = by + 52
                for line in textwrap.wrap(str(it.get("note", ""))[:46], 23)[:2]:
                    d.text((cx, yy), line, font=get_font(15, bold=False), fill=(230, 244, 252, int(245 * ga)), anchor="ms")
                    yy += 20
            frame.alpha_composite(ov)
            return frame.convert("RGB")

        return render

    # 6. HABITAT RADAR (minimalist flat-vector world map + animated pulsing radar pings)
    if tpl == "habitat_radar":
        bg = make_bg(theme_dark)
        ac, warm = theme_dark["accent"], (236, 72, 84)
        active_regions = [str(r).lower().strip().replace(" ", "_") for r in (regions or ["global"])]

        def render(t, dur):
            frame = draw_volumetric_rays(bg.copy().convert("RGBA"), t, theme_dark, 0.35)
            frame = draw_particles(frame, particles, theme_dark, t)
            map_ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(map_ov, "RGBA")
            mx, my, mw, mh = 110, 175, W - 220, 415
            d.rounded_rectangle((mx - 12, my - 12, mx + mw + 12, my + mh + 12), radius=16, fill=(4, 16, 26, 175), outline=ac + (90,), width=1)
            for lat in range(1, 4):
                yy = my + int(mh * lat / 4)
                d.line((mx, yy, mx + mw, yy), fill=ac + (34,), width=1)
            for lon in range(1, 6):
                xx = mx + int(mw * lon / 6)
                d.line((xx, my, xx, my + mh), fill=ac + (34,), width=1)
            for poly in WORLD_CONTINENTS:
                pts = [(mx + px * mw, my + py * mh) for px, py in poly]
                d.polygon(pts, fill=(18, 48, 66, 215), outline=ac + (120,), width=1)
            for k, reg in enumerate(active_regions[:4]):
                cx_n, cy_n = REGION_COORDS.get(reg, (0.50, 0.48))
                px, py = int(mx + cx_n * mw), int(my + cy_n * mh)
                prog = ((t * 0.75 + k * 0.35) % 1.0)
                rr = int(12 + prog * 68)
                d.ellipse((px - rr, py - rr, px + rr, py + rr), outline=warm + (int(220 * (1 - prog)),), width=3)
                d.ellipse((px - 8, py - 8, px + 8, py + 8), fill=warm + (245,), outline=(255, 255, 255), width=2)
            d.text((W // 2, 132), (callout or "GLOBAL HABITAT").upper()[:36], font=get_font(34), fill=(248, 252, 255, 248), anchor="ms")
            if sub:
                d.text((W // 2, 158), sub.upper()[:52], font=get_font(16, bold=False), fill=ac + (225,), anchor="ms")
            frame.alpha_composite(map_ov)
            return frame.convert("RGB")

        return render

    # 7. SURVIVAL CHECKLIST (smooth sliding numbered action cards)
    if tpl == "survival_checklist" and items:
        bg = make_bg(theme_dark)
        ac = (78, 240, 172)

        def render(t, dur):
            frame = draw_volumetric_rays(bg.copy().convert("RGBA"), t, theme_dark, 0.45)
            frame = draw_particles(frame, particles, theme_dark, t)
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(ov, "RGBA")
            d.text((W // 2, 146), (callout or "SURVIVAL PROTOCOL").upper()[:32], font=get_font(36), fill=(248, 252, 255, 250), anchor="ms")
            if sub:
                d.text((W // 2, 176), sub.upper()[:48], font=get_font(17, bold=False), fill=ac + (225,), anchor="ms")
            count = min(5, len(items))
            row_h = min(70, 340 // max(1, count))
            sy = 215
            for k, it in enumerate(items[:count]):
                g = ease_out((t - 0.25 - k * max(0.32, (dur - 2.2) / max(3, count + 1))) / 0.55)
                if g <= 0:
                    continue
                shift = int((1 - g) * 85)
                xl = 140 - shift
                yy = sy + k * row_h
                d.rounded_rectangle((xl, yy, W - 140 - shift, yy + row_h - 12), radius=12, fill=(6, 26, 32, int(220 * g)), outline=ac + (int(155 * g),), width=2)
                cy = yy + (row_h - 12) // 2
                d.ellipse((xl + 18, cy - 15, xl + 48, cy + 15), fill=ac + (int(240 * g),))
                d.text((xl + 33, cy), str(k + 1), font=get_font(18), fill=(4, 20, 18), anchor="mm")
                d.text((xl + 68, cy), str(it.get("label", ""))[:40], font=get_font(22), fill=(244, 252, 255, int(255 * g)), anchor="lm")
                note = str(it.get("note", ""))[:26]
                if note:
                    d.text((W - 165 - shift, cy), note, font=get_font(16, bold=False), fill=ac + (int(220 * g),), anchor="rm")
            frame.alpha_composite(ov)
            return frame.convert("RGB")

        return render

    # 8. DEPTH / PRESSURE VERTICAL DESCENT
    if tpl == "depth_pressure":
        bg = make_bg(theme_dark)
        body, tail, has_tail = (rigs.get_creature_sprites(subj, xray=False) if subj != "generic" else (None, None, False))
        full = None
        if body is not None:
            full = Image.new("RGBA", (920, 340), (0, 0, 0, 0))
            draw_creature(full, body, tail, has_tail, 12, 20, 0.0, scale=0.96, subject=subj)
        target_val, _, (_, suffix) = parse_number_for_counter(callout or "2,000 M")
        max_m = int(target_val) if target_val else 2000
        unit_sfx = suffix or "M"

        def render(t, dur):
            p = t / max(0.1, dur)
            ac = theme_dark["accent"]
            frame = draw_volumetric_rays(bg.copy().convert("RGBA"), t, theme_dark, max(0.12, 0.72 * (1.0 - p)))
            frame = draw_particles(frame, particles, theme_dark, t)
            if full is not None:
                wt = full.resize((690, 255), Image.BICUBIC).rotate(48 + math.sin(t * 1.1) * 2.5, resample=Image.BICUBIC, expand=True)
                frame.alpha_composite(wt, (295, int(10 + p * 145)))
            else:
                # Stylized descending submersible probe + glowing sonar cone for non-creature topics
                sub_ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                sd = ImageDraw.Draw(sub_ov, "RGBA")
                scx, scy = W // 2 - 20, int(185 + p * 235)
                sd.line((scx, 0, scx, scy - 26), fill=ac + (90,), width=2)
                for k in range(3):
                    pr = ((t * 0.7 + k * 0.33) % 1.0)
                    rr = int(34 + pr * 115)
                    sd.ellipse((scx - rr, scy - rr, scx + rr, scy + rr), outline=ac + (int(145 * (1 - pr)),), width=2)
                sd.polygon([(scx - 16, scy + 24), (scx + 16, scy + 24), (scx + 125, scy + 230), (scx - 125, scy + 230)], fill=ac + (34,))
                sd.rounded_rectangle((scx - 42, scy - 22, scx + 42, scy + 24), radius=20, fill=(24, 52, 68, 240), outline=ac + (235,), width=2)
                sd.ellipse((scx - 14, scy - 10, scx + 14, scy + 18), fill=(195, 248, 255, 235), outline=(255, 255, 255), width=2)
                sd.rectangle((scx - 12, scy - 32, scx + 12, scy - 20), fill=(16, 38, 52, 245), outline=ac + (200,), width=1)
                frame.alpha_composite(sub_ov)
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(ov, "RGBA")
            rx = W - 125
            d.line((rx, 110, rx, 560), fill=ac + (150,), width=2)
            off = int((t * 38) % 45)
            for yy in range(110, 561, 45):
                if yy + off <= 560:
                    d.line((rx - 14, yy + off, rx, yy + off), fill=ac + (130,), width=2)
            cur = int(p * max_m)
            d.rounded_rectangle((rx - 185, 310, rx - 18, 360), radius=8, fill=(4, 18, 28, 220), outline=ac + (215,), width=2)
            d.text((rx - 101, 335), f"{cur:,} {unit_sfx}"[:12], font=get_font(23), fill=(240, 252, 255, 250), anchor="mm")
            d.text((92, 200), (callout or f"{max_m:,} {unit_sfx}").upper()[:24], font=get_font(38), fill=(248, 252, 255, 245), anchor="ls")
            if sub:
                d.text((92, 234), sub.upper()[:40], font=get_font(18, bold=False), fill=ac + (225,), anchor="ls")
            frame.alpha_composite(ov)
            return frame.convert("RGB")

        return render

    # 9. SHIP INCIDENT (moonlit 1820 rigged ship + rising twin-lobe whale fluke)
    if tpl == "ship_incident":
        bg = make_bg(theme_dark)
        ship = rigs.get_whaling_ship()
        _, tail, _ = rigs.get_creature_sprites("sperm_whale", xray=False)

        def render(t, dur):
            frame = draw_volumetric_rays(bg.copy().convert("RGBA"), t, theme_dark, 0.55)
            mg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            md = ImageDraw.Draw(mg, "RGBA")
            md.ellipse((870, 28, 1080, 238), fill=(150, 220, 240, 56))
            md.ellipse((920, 78, 1030, 188), fill=(220, 240, 250, 140))
            frame.alpha_composite(mg.filter(ImageFilter.GaussianBlur(14)))
            disc = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(disc, "RGBA").ellipse((932, 90, 1018, 176), fill=(235, 246, 252, 238))
            frame.alpha_composite(disc)
            frame = draw_particles(frame, particles, theme_dark, t)
            d = ImageDraw.Draw(frame, "RGBA")
            pts_b = [(0, H)] + [(x, 435 + math.sin(x * 0.011 + t * 1.1) * 14 + math.cos(x * 0.02 - t * 0.7) * 6) for x in range(0, W + 32, 32)] + [(W, H)]
            d.polygon(pts_b, fill=(8, 30, 44, 235))
            impact = ease_out(min(1.0, max(0.0, t - dur * 0.35) / 0.8))
            ship_rot = ship.rotate(math.sin(t * 1.15) * 3.0 + impact * 10.5, resample=Image.BICUBIC, expand=True)
            frame.alpha_composite(ship_rot, (int(310 - impact * 16), int(212 + math.sin(t * 1.0) * 6 + impact * 18)))
            rise = ease_out(min(1.0, max(0.0, t - dur * 0.20) / 1.1))
            t_rot = tail.resize((270, 270), Image.BICUBIC).rotate(90 + math.sin(t * 1.3) * 5, resample=Image.BICUBIC, expand=True)
            frame.alpha_composite(t_rot, (745, int(475 - rise * 235)))
            fg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d2 = ImageDraw.Draw(fg, "RGBA")
            pts_f = [(0, H)] + [(x, 468 + math.sin(x * 0.015 - t * 1.4) * 13) for x in range(0, W + 32, 32)] + [(W, H)]
            d2.polygon(pts_f, fill=(3, 14, 22, 245))
            d2.line(pts_f[1:-1], fill=(100, 200, 220, 88), width=2)
            la = ease_out(t / 0.9)
            d2.text((195, 190), (callout or "HISTORICAL INCIDENT").upper()[:28], font=get_font(34), fill=(248, 252, 255, int(250 * la)), anchor="ls")
            if sub:
                d2.text((195, 222), sub.upper()[:40], font=get_font(17, bold=False), fill=(230, 120, 126, int(230 * la)), anchor="ls")
            frame.alpha_composite(fg)
            return frame.convert("RGB")

        return render

    # 10. STAT COUNTER (default universal kinetic rolling number inside glowing radar rings!)
    bg = make_bg(theme_dark)
    ac, warm = theme_dark["accent"], theme_dark["warm"]
    raw_lbl = callout or str(scene.get("on_screen_text") or "KEY FACT")
    val, mode_num, (prefix, suffix) = parse_number_for_counter(raw_lbl)

    def render_stat(t, dur):
        frame = draw_volumetric_rays(bg.copy().convert("RGBA"), t, theme_dark, 0.55)
        frame = draw_particles(frame, particles, theme_dark, t)
        draw_blueprint_grid(frame, theme_dark, alpha=20)
        cx, cy = W // 2, 345
        p = ease_out(min(1.0, t / 1.8))
        rad_main = 212
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow, "RGBA")
        # Pulsing outer radar rings + sweep progress arc
        for k in range(3):
            rr = int(195 + k * 56 + ((t * 16) % 56))
            gd.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=ac + (max(14, 95 - k * 28),), width=2)
        gd.arc((cx - rad_main, cy - rad_main, cx + rad_main, cy + rad_main), start=-90, end=-90 + int(360 * p), fill=ac + (235,), width=9)
        frame.alpha_composite(glow.filter(ImageFilter.GaussianBlur(5)))
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov, "RGBA")
        d.arc((cx - rad_main, cy - rad_main, cx + rad_main, cy + rad_main), start=-90, end=-90 + int(360 * p), fill=(235, 253, 255, 245), width=3)
        if val is not None:
            cur = val * p
            num_txt = f"{cur:,.1f}" if mode_num == "float" else f"{int(round(cur)):,}"
            display = f"{prefix} {num_txt} {suffix}".strip()
        else:
            display = raw_lbl.upper()[:22]
        fsize = 62 if len(display) <= 8 else (48 if len(display) <= 13 else 36)
        d.text((cx, cy - 8), display, font=get_font(fsize), fill=(248, 253, 255, 255), anchor="mm", stroke_width=3, stroke_fill=(2, 12, 20))
        if sub:
            d.text((cx, cy + 54), sub.upper()[:38], font=get_font(18, bold=False), fill=warm + (int(240 * p),), anchor="mm")
        frame.alpha_composite(ov)
        return frame.convert("RGB")

    return render_stat


def render_motion_scene(template, scene, dur, out_mp4, subject="sperm_whale"):
    render_fn = make_scene_renderer(template, scene, subject=subject)
    frames = max(int(round(dur * FPS)), FPS)
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        out_mp4,
    ]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for n in range(frames):
        ff.stdin.write(render_fn(n / FPS, frames / FPS).tobytes())
    ff.stdin.close()
    if ff.wait():
        raise SystemExit(f"ffmpeg failed rendering motion scene: {template}")
    return out_mp4
