"""Studio-grade 2D flat-vector motion-graphics renderer (24fps, 1280x720).

Hand-crafted crisp SVG vector rigs rasterized once via rsvg-convert, then animated
in Pillow with soft volumetric light rays, glowing sonar rings (Gaussian bloom),
cyan energy streaks, articulated whale fluke & diver recoil, rising bubble streams,
parallax particles, callout lines, and smooth easing.
"""
import math
import os
import random
import subprocess
from PIL import Image, ImageDraw, ImageFilter, ImageFont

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
_sprite_cache = {}


def _pick(paths):
    for p in paths:
        if os.path.exists(p):
            return p
    return None


FONT_BOLD = _pick(FONT_BOLD_CANDIDATES)
FONT_REG = _pick(FONT_REG_CANDIDATES)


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


def _svg_to_rgba(name, svg_body, w, h):
    key = (name, w, h)
    if key in _sprite_cache:
        return _sprite_cache[key]
    os.makedirs("work/_sprites", exist_ok=True)
    svg_p = f"work/_sprites/{name}_{w}x{h}.svg"
    png_p = f"work/_sprites/{name}_{w}x{h}.png"
    with open(svg_p, "w", encoding="utf-8") as f:
        f.write(svg_body)
    subprocess.run(
        ["rsvg-convert", "-w", str(w), "-h", str(h), "-o", png_p, svg_p],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    img = Image.open(png_p).convert("RGBA")
    _sprite_cache[key] = img
    return img


# ---------------------------------------------------------------------------
# Hand-crafted stylized 2D flat-vector SVG rigs (anatomically unmistakable!)
# ---------------------------------------------------------------------------

def get_sperm_whale_body(xray=False):
    """Stylized dark-slate Sperm Whale facing LEFT (head on left, peduncle on right).
    Canvas: 760x300 (tail fluke rendered separately for smooth swimming articulation).
    """
    if xray:
        svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 300">
  <defs>
    <linearGradient id="xg" x1="0" y1="0" x2="1" y2="0.2">
      <stop offset="0%" stop-color="#0d3544" stop-opacity="0.72"/>
      <stop offset="55%" stop-color="#07202c" stop-opacity="0.58"/>
      <stop offset="100%" stop-color="#04151e" stop-opacity="0.45"/>
    </linearGradient>
    <radialGradient id="organ" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0%" stop-color="#a8fbff" stop-opacity="0.95"/>
      <stop offset="55%" stop-color="#22d3ee" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="#0891b2" stop-opacity="0.0"/>
    </radialGradient>
    <radialGradient id="brain" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0%" stop-color="#fef08a" stop-opacity="0.9"/>
      <stop offset="60%" stop-color="#38bdf8" stop-opacity="0.4"/>
      <stop offset="100%" stop-color="#0891b2" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <!-- Outer translucent silhouette -->
  <path d="M52,66 C88,46 188,36 300,39 C365,41 428,46 472,49 C492,38 510,36 525,46
           C540,56 565,58 592,66 C638,80 688,108 746,128 L746,154
           C688,176 626,198 566,204 C488,214 398,212 315,204
           C288,201 268,195 256,190 L132,193 C106,193 90,185 88,174
           C92,167 108,166 135,169 L246,172 C192,174 114,174 68,162
           C40,154 24,132 24,106 C24,84 35,74 52,66 Z"
        fill="url(#xg)" stroke="#38e8ff" stroke-width="2.5" stroke-opacity="0.9"/>
  <!-- Glowing spermaceti acoustic organ -->
  <ellipse cx="152" cy="96" rx="108" ry="38" fill="url(#organ)"/>
  <path d="M56,96 C92,68 205,64 252,92 C230,118 112,126 56,96 Z"
        fill="#22d3ee" fill-opacity="0.22" stroke="#7ef9ff" stroke-width="2"/>
  <!-- Sound channel junk lenses -->
  <ellipse cx="115" cy="136" rx="48" ry="13" fill="#22d3ee" fill-opacity="0.28" stroke="#67e8f9" stroke-width="1.5"/>
  <ellipse cx="182" cy="139" rx="34" ry="11" fill="#22d3ee" fill-opacity="0.24" stroke="#67e8f9" stroke-width="1.4"/>
  <!-- Largest brain glow -->
  <ellipse cx="294" cy="108" rx="32" ry="26" fill="url(#brain)"/>
  <ellipse cx="294" cy="108" rx="22" ry="17" fill="#fde047" fill-opacity="0.45" stroke="#fef08a" stroke-width="1.8"/>
  <!-- Skull & spine wireframe -->
  <path d="M312,108 C395,104 495,112 588,124 C645,131 698,136 742,141"
        fill="none" stroke="#99f6e4" stroke-width="5" stroke-linecap="round" stroke-dasharray="14 6"/>
  <!-- Ribcage -->
  <g stroke="#22d3ee" stroke-width="3" fill="none" stroke-linecap="round" stroke-opacity="0.88">
    <path d="M352,106 Q364,152 346,192"/>
    <path d="M380,106 Q394,154 374,196"/>
    <path d="M408,108 Q422,155 404,196"/>
    <path d="M436,110 Q450,154 434,194"/>
    <path d="M464,113 Q476,152 462,190"/>
    <path d="M492,116 Q502,149 489,184"/>
    <path d="M520,119 Q528,146 516,178"/>
    <path d="M548,122 Q554,143 544,172"/>
  </g>
  <!-- Lower jawbone + conical teeth -->
  <path d="M268,186 L96,184" stroke="#a5f3fc" stroke-width="5" stroke-linecap="round"/>
  <g fill="#e0f2fe">
    <polygon points="108,181 112,172 116,181"/>
    <polygon points="124,181 128,172 132,181"/>
    <polygon points="140,181 144,172 148,181"/>
    <polygon points="156,181 160,172 164,181"/>
    <polygon points="172,181 176,172 180,181"/>
    <polygon points="188,181 192,172 196,181"/>
    <polygon points="204,181 208,173 212,181"/>
  </g>
  <!-- Pectoral flipper skeleton -->
  <path d="M326,182 C336,216 364,238 386,232 C398,228 388,200 368,184 Z"
        fill="#0b2e3d" fill-opacity="0.7" stroke="#22d3ee" stroke-width="2"/>
  <line x1="342" y1="190" x2="375" y2="222" stroke="#67e8f9" stroke-width="2.2"/>
  <line x1="352" y1="188" x2="381" y2="212" stroke="#67e8f9" stroke-width="1.6"/>
  <line x1="336" y1="196" x2="360" y2="224" stroke="#67e8f9" stroke-width="1.6"/>
</svg>"""
        return _svg_to_rgba("whale_xray", svg, 760, 300)

    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 300">
  <defs>
    <linearGradient id="wb" x1="0.15" y1="0" x2="0.6" y2="1">
      <stop offset="0%" stop-color="#3c5d6f"/>
      <stop offset="32%" stop-color="#223b4a"/>
      <stop offset="72%" stop-color="#142632"/>
      <stop offset="100%" stop-color="#0b1720"/>
    </linearGradient>
    <linearGradient id="wrim" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#7ef9ff" stop-opacity="0.85"/>
      <stop offset="30%" stop-color="#67b8cc" stop-opacity="0.5"/>
      <stop offset="100%" stop-color="#224a5e" stop-opacity="0.15"/>
    </linearGradient>
    <linearGradient id="belly" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#1d3544"/>
      <stop offset="100%" stop-color="#0e1d26"/>
    </linearGradient>
  </defs>
  <!-- Main muscular body with unmistakable boxy sperm whale head & dorsal hump -->
  <path d="M52,66 C88,46 188,36 300,39 C365,41 428,46 472,49 C492,38 510,36 525,46
           C540,56 565,58 592,66 C638,80 688,108 746,128 L746,154
           C688,176 626,198 566,204 C488,214 398,212 315,204
           C288,201 268,195 256,190 L246,174 C192,175 114,174 68,162
           C40,154 24,132 24,106 C24,84 35,74 52,66 Z"
        fill="url(#wb)"/>
  <!-- Subtle volumetric rim light along the forehead & back -->
  <path d="M52,66 C88,46 188,36 300,39 C365,41 428,46 472,49 C492,38 510,36 525,46
           C540,56 565,58 592,66 C638,80 688,108 746,128"
        fill="none" stroke="url(#wrim)" stroke-width="4" stroke-linecap="round"/>
  <!-- Soft forehead sheen / melon highlight -->
  <path d="M40,92 C72,62 178,52 278,56 C240,80 120,96 40,92 Z"
        fill="#5b8b9e" fill-opacity="0.22"/>
  <!-- Lower jaw (distinct slender sperm whale jaw) -->
  <path d="M268,186 L126,193 C102,193 88,184 86,175 C94,167 116,168 148,171 L262,174 Z"
        fill="url(#belly)" stroke="#2c4e60" stroke-width="1.5"/>
  <!-- Faint conical teeth along jaw -->
  <g fill="#cfe6ed" fill-opacity="0.88">
    <polygon points="104,172 108,164 112,172"/>
    <polygon points="118,172 122,164 126,172"/>
    <polygon points="132,172 136,165 140,172"/>
    <polygon points="146,172 150,165 154,172"/>
    <polygon points="160,173 164,166 168,173"/>
    <polygon points="174,173 178,167 182,173"/>
    <polygon points="188,173 192,168 196,173"/>
  </g>
  <!-- Skin wrinkle/ridge texture lines (classic sperm whale look) -->
  <g stroke="#0e1e28" stroke-width="2.4" fill="none" stroke-opacity="0.62" stroke-linecap="round">
    <path d="M350,86 C375,112 372,148 358,178"/>
    <path d="M388,82 C414,110 412,148 398,178"/>
    <path d="M428,84 C450,112 448,146 436,174"/>
    <path d="M468,90 C486,114 484,142 474,168"/>
    <path d="M510,96 C524,118 524,142 514,164"/>
    <path d="M556,106 C566,124 566,142 558,158"/>
  </g>
  <!-- Squid-sucker battle scars on the head -->
  <g stroke="#82abb8" stroke-width="1.4" fill="none" stroke-opacity="0.34" stroke-linecap="round">
    <path d="M98,108 L136,114"/>
    <path d="M112,126 L154,118"/>
    <path d="M172,94 L208,102"/>
    <path d="M188,144 L224,136"/>
    <path d="M236,112 L252,126"/>
  </g>
  <!-- Dark snout / sonar impact glow edge -->
  <path d="M44,72 C25,84 18,112 30,138" fill="none" stroke="#78e8f5" stroke-width="2.2" stroke-opacity="0.45" stroke-linecap="round"/>
  <!-- Small sharp sperm whale eye -->
  <ellipse cx="268" cy="148" rx="6.5" ry="4.5" fill="#071017"/>
  <circle cx="266" cy="147" r="2.1" fill="#aef7ff"/>
  <!-- Stubby rounded pectoral flipper -->
  <path d="M322,174 C332,212 362,238 386,232 C402,226 392,196 368,176 Z"
        fill="#162b38" stroke="#3c6274" stroke-width="1.6"/>
  <!-- Dorsal ridge knuckles along back -->
  <path d="M542,60 C554,54 564,58 574,64 C584,62 594,66 604,72 C614,72 624,78 634,84"
        fill="none" stroke="#4f7c90" stroke-width="3" stroke-linecap="round" stroke-opacity="0.65"/>
</svg>"""
    return _svg_to_rgba("whale_body", svg, 760, 300)


def get_sperm_whale_tail(xray=False):
    """Articulated horizontal sperm whale tail fluke (pivot at left-center)."""
    if xray:
        svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 180">
  <path d="M4,90 C46,72 108,34 156,14 C168,10 174,18 166,34 C150,62 128,78 118,90
           C128,102 150,118 166,146 C174,162 168,170 156,166 C108,146 46,108 4,90 Z"
        fill="#082836" fill-opacity="0.65" stroke="#38e8ff" stroke-width="2.4"/>
  <line x1="10" y1="90" x2="118" y2="90" stroke="#99f6e4" stroke-width="3" stroke-dasharray="10 6"/>
</svg>"""
        return _svg_to_rgba("whale_tail_xray", svg, 180, 180)
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 180">
  <defs>
    <linearGradient id="tg" x1="0" y1="0" x2="1" y2="0.5">
      <stop offset="0%" stop-color="#1b3240"/>
      <stop offset="100%" stop-color="#0b1720"/>
    </linearGradient>
  </defs>
  <path d="M4,90 C46,72 108,34 156,14 C168,10 174,18 166,34 C150,62 128,78 118,90
           C128,102 150,118 166,146 C174,162 168,170 156,166 C108,146 46,108 4,90 Z"
        fill="url(#tg)" stroke="#4c7a8e" stroke-width="2" stroke-opacity="0.65"/>
</svg>"""
    return _svg_to_rgba("whale_tail", svg, 180, 180)


def get_scuba_diver():
    """Clean stylized flat-vector silhouette of a scuba diver facing RIGHT."""
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 260 150">
  <defs>
    <linearGradient id="dv" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#1c303e"/>
      <stop offset="100%" stop-color="#081219"/>
    </linearGradient>
    <linearGradient id="tk" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#3c5a6c"/>
      <stop offset="100%" stop-color="#1c2f3b"/>
    </linearGradient>
  </defs>
  <!-- Scuba tank on back -->
  <rect x="96" y="28" width="76" height="24" rx="11" transform="rotate(-14 134 40)" fill="url(#tk)" stroke="#68a7ba" stroke-width="1.5" stroke-opacity="0.6"/>
  <rect x="166" y="22" width="12" height="14" rx="3" transform="rotate(-14 172 29)" fill="#62869a"/>
  <!-- Regulator hose curve -->
  <path d="M174,29 C198,26 218,38 214,62" fill="none" stroke="#426778" stroke-width="3" stroke-linecap="round"/>
  <!-- Back leg + fin -->
  <path d="M98,84 L52,102 L14,124 L20,136 L62,114 L106,96 Z" fill="#0d1b24"/>
  <!-- Front leg + fin -->
  <path d="M104,76 L58,82 L12,92 L12,106 L62,96 L112,90 Z" fill="url(#dv)"/>
  <!-- Torso (wetsuit silhouette) -->
  <path d="M98,74 C118,62 162,56 190,62 C202,65 204,78 192,84 C162,94 120,96 98,90 Z"
        fill="url(#dv)" stroke="#5ba4b8" stroke-width="1.5" stroke-opacity="0.5"/>
  <!-- Arms reaching slightly forward/down for balance -->
  <path d="M178,76 L196,104 L222,110" fill="none" stroke="#132530" stroke-width="11" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M184,74 L206,94 L232,96" fill="none" stroke="#1f3847" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>
  <!-- Head & diving mask -->
  <circle cx="206" cy="56" r="19" fill="#0d1b24" stroke="#5ba4b8" stroke-width="1.4" stroke-opacity="0.55"/>
  <!-- Glowing visor -->
  <path d="M214,47 C225,47 228,58 223,64 L212,62 C210,56 211,50 214,47 Z" fill="#9ff7ff" fill-opacity="0.92"/>
  <path d="M215,49 C221,49 223,54 221,58" fill="none" stroke="#ffffff" stroke-width="2" stroke-linecap="round"/>
  <!-- Regulator mouthpiece -->
  <circle cx="222" cy="69" r="5" fill="#4f7486"/>
</svg>"""
    return _svg_to_rgba("scuba_diver", svg, 260, 150)


def get_whaling_ship():
    """Detailed stylized 1820 wooden whaling ship silhouette (Essex-style)."""
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 300">
  <defs>
    <linearGradient id="sail" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#c9d6dc" stop-opacity="0.88"/>
      <stop offset="100%" stop-color="#5d7886" stop-opacity="0.72"/>
    </linearGradient>
    <linearGradient id="hull" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#2c3944"/>
      <stop offset="100%" stop-color="#0d151c"/>
    </linearGradient>
  </defs>
  <!-- Bowsprit -->
  <line x1="330" y1="212" x2="404" y2="180" stroke="#1f2e3a" stroke-width="6" stroke-linecap="round"/>
  <!-- Masts -->
  <line x1="128" y1="210" x2="128" y2="80" stroke="#1d2c36" stroke-width="6"/>
  <line x1="214" y1="212" x2="214" y2="34" stroke="#1d2c36" stroke-width="7"/>
  <line x1="296" y1="212" x2="296" y2="72" stroke="#1d2c36" stroke-width="6"/>
  <!-- Rigging -->
  <g stroke="#648394" stroke-width="1.2" stroke-opacity="0.45">
    <line x1="214" y1="42" x2="128" y2="90"/>
    <line x1="214" y1="42" x2="296" y2="80"/>
    <line x1="296" y1="80" x2="394" y2="184"/>
    <line x1="128" y1="90" x2="68" y2="208"/>
  </g>
  <!-- Sails -->
  <path d="M96,112 C126,104 146,108 164,114 C168,140 162,162 156,176 C132,168 112,168 92,174 C98,150 98,132 96,112 Z" fill="url(#sail)"/>
  <path d="M170,66 C208,56 238,60 264,68 C272,96 266,118 258,130 C226,122 198,122 168,130 C174,104 174,84 170,66 Z" fill="url(#sail)"/>
  <path d="M166,136 C204,126 238,130 268,138 C276,162 270,180 262,192 C228,184 196,184 164,192 C170,168 170,152 166,136 Z" fill="url(#sail)"/>
  <path d="M262,98 C294,90 318,94 338,100 C344,124 338,144 332,158 C306,150 282,150 260,156 C266,132 266,114 262,98 Z" fill="url(#sail)"/>
  <path d="M312,90 L388,180 C360,178 338,176 318,180 Z" fill="url(#sail)" fill-opacity="0.82"/>
  <!-- Hull -->
  <path d="M62,202 L348,200 L330,248 C290,262 130,264 78,244 Z" fill="url(#hull)" stroke="#4c6b7c" stroke-width="2"/>
  <!-- Hull cabin stripe & lantern glow -->
  <line x1="78" y1="222" x2="338" y2="220" stroke="#e0ac5c" stroke-width="2.5" stroke-opacity="0.65"/>
  <circle cx="96" cy="212" r="4" fill="#fde047"/>
  <circle cx="318" cy="212" r="3.5" fill="#fde047"/>
</svg>"""
    return _svg_to_rgba("whaling_ship", svg, 420, 300)


# ---------------------------------------------------------------------------
# Background & atmospheric helpers
# ---------------------------------------------------------------------------

def make_ocean_bg(deep_dark=False):
    """Deep dark teal & navy gradient underwater canvas with subtle rippling surface."""
    img = Image.new("RGB", (W, H), (2, 12, 20))
    d = ImageDraw.Draw(img)
    if deep_dark:
        top, mid, bot = (4, 24, 34), (2, 13, 22), (1, 5, 10)
    else:
        top, mid, bot = (12, 58, 72), (5, 28, 42), (2, 10, 18)
    for y in range(H):
        f = y / max(1, H - 1)
        if f < 0.45:
            u = f / 0.45
            c = tuple(int(top[k] + (mid[k] - top[k]) * u) for k in range(3))
        else:
            u = (f - 0.45) / 0.55
            c = tuple(int(mid[k] + (bot[k] - mid[k]) * u) for k in range(3))
        d.line((0, y, W, y), fill=c)

    # Soft central radial ambient glow near surface
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow, "RGBA")
    cx, cy = int(W * 0.48), -30
    for r, a in ((560, 28), (420, 26), (290, 22), (180, 18)):
        gd.ellipse((cx - r, cy - r * 0.65, cx + r, cy + r * 0.85), fill=(48, 178, 198, a))
    glow = glow.filter(ImageFilter.GaussianBlur(28))
    return Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")


def make_particles(seed=7, count=64):
    r = random.Random(seed)
    pts = []
    for _ in range(count):
        depth = r.uniform(0.35, 1.0)
        pts.append(
            {
                "x": r.uniform(0, W),
                "y": r.uniform(0, H),
                "r": r.uniform(1.0, 2.8) * depth,
                "vx": r.uniform(-8, 8) * depth,
                "vy": r.uniform(-14, -4) * depth,
                "phase": r.uniform(0, math.tau),
                "alpha": int(r.uniform(55, 155) * depth),
                "cyan": r.random() < 0.6,
            }
        )
    return pts


def draw_volumetric_rays(base_rgba, t, intensity=1.0):
    rays = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(rays, "RGBA")
    specs = [
        (0.14, 0.08, 0.24, 0.04, 24),
        (0.32, 0.11, 0.46, 0.05, 34),
        (0.50, 0.13, 0.68, 0.06, 38),
        (0.68, 0.09, 0.84, 0.04, 26),
        (0.84, 0.07, 0.96, 0.03, 18),
    ]
    for k, (x_top, w_top, x_bot, w_bot, base_a) in enumerate(specs):
        sway = math.sin(t * 0.45 + k * 1.3) * 28
        xt = int(W * x_top + sway * 0.35)
        wt = int(W * w_top)
        xb = int(W * x_bot + sway)
        wb = int(W * w_bot)
        al = max(6, int(base_a * intensity * (0.85 + 0.15 * math.sin(t * 0.7 + k))))
        d.polygon([(xt - wt // 2, 0), (xt + wt // 2, 0), (xb + wb, H), (xb - wb, H)], fill=(120, 232, 248, al))
    rays = rays.filter(ImageFilter.GaussianBlur(18))
    return Image.alpha_composite(base_rgba, rays)


def draw_particles(rgba, particles, t):
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov, "RGBA")
    for p in particles:
        x = (p["x"] + t * p["vx"] + math.sin(t * 0.7 + p["phase"]) * 8) % W
        y = (p["y"] + t * p["vy"]) % H
        pulse = 0.72 + 0.28 * math.sin(t * 1.8 + p["phase"])
        al = int(p["alpha"] * pulse)
        col = (128, 242, 255, al) if p["cyan"] else (235, 250, 255, al)
        r = p["r"]
        d.ellipse((x - r, y - r, x + r, y + r), fill=col)
    return Image.alpha_composite(rgba, ov)


def draw_rippling_surface(rgba, t):
    d = ImageDraw.Draw(rgba, "RGBA")
    pts = [(0, 0)]
    for x in range(0, W + 40, 40):
        y = 18 + math.sin(x * 0.012 + t * 1.4) * 7 + math.cos(x * 0.025 - t * 0.9) * 3
        pts.append((x, y))
    pts.append((W, 0))
    d.polygon(pts, fill=(140, 236, 250, 52))
    d.line(pts[1:-1], fill=(205, 250, 255, 95), width=2)


def draw_whale_with_fluke(canvas, whale_body, whale_tail, x, y, t, scale=1.0):
    """Composite whale body + smoothly articulating tail fluke."""
    if abs(scale - 1.0) > 0.01:
        bw, bh = int(whale_body.width * scale), int(whale_body.height * scale)
        tw, th = int(whale_tail.width * scale), int(whale_tail.height * scale)
        wb = whale_body.resize((bw, bh), Image.BILINEAR)
        wt = whale_tail.resize((tw, th), Image.BILINEAR)
    else:
        wb, wt = whale_body, whale_tail
    sway_deg = math.sin(t * 1.65) * 10.5
    tail_rot = wt.rotate(sway_deg, resample=Image.BICUBIC, expand=True)
    tx = int(x + wb.width - 28 * scale - tail_rot.width * 0.14)
    ty = int(y + wb.height * 0.47 - tail_rot.height * 0.5)
    canvas.alpha_composite(tail_rot, (max(-400, min(W + 400, tx)), max(-400, min(H + 400, ty))))
    canvas.alpha_composite(wb, (int(x), int(y)))


def draw_sonar_burst(canvas, origin_x, origin_y, t, burst_start, callout_label, sub_label=""):
    """Concentric glowing white/cyan sonar soundwaves + sharp energy streaks + callout label."""
    dt = t - burst_start
    if dt < 0:
        return
    glow_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sharp_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow_layer, "RGBA")
    sd = ImageDraw.Draw(sharp_layer, "RGBA")

    # 5 staggered pulsing concentric sonar arcs directed leftward toward the diver
    for k in range(5):
        age = dt - k * 0.40
        if age <= 0:
            continue
        cycle = age % 2.5
        prog = cycle / 2.5
        rad = 38 + ease_out(prog) * 480
        alpha = max(0.0, (1.0 - prog) ** 1.2)
        al_glow = int(205 * alpha)
        al_core = int(250 * alpha)
        bbox = (origin_x - rad, origin_y - rad * 0.85, origin_x + rad, origin_y + rad * 0.85)
        gd.arc(bbox, start=128, end=232, fill=(34, 232, 255, al_glow), width=14)
        sd.arc(bbox, start=128, end=232, fill=(235, 253, 255, al_core), width=3)

    # Sharp tapered cyan energy streaks bursting forward from whale forehead
    streak_prog = min(1.0, dt / 1.15)
    if dt < 3.8:
        fade = max(0.0, 1.0 - max(0.0, dt - 1.2) / 2.6)
        for ang_deg, length_base in ((-28, 195), (-14, 275), (0, 325), (14, 265), (28, 185)):
            ang = math.radians(180 + ang_deg)
            perp = ang + math.pi / 2
            r0 = 26 + streak_prog * 70
            r1 = r0 + length_base * (0.35 + 0.65 * ease_out(streak_prog))
            hw = 4.2
            p0a = (origin_x + math.cos(ang) * r0 + math.cos(perp) * hw, origin_y + math.sin(ang) * r0 + math.sin(perp) * hw)
            p0b = (origin_x + math.cos(ang) * r0 - math.cos(perp) * hw, origin_y + math.sin(ang) * r0 - math.sin(perp) * hw)
            p1 = (origin_x + math.cos(ang) * r1, origin_y + math.sin(ang) * r1)
            gd.polygon([p0a, p1, p0b], fill=(34, 232, 255, int(195 * fade)))
            sd.line(((origin_x + math.cos(ang) * r0, origin_y + math.sin(ang) * r0), p1), fill=(242, 254, 255, int(235 * fade)), width=2)

    # Bright impact flash right at whale forehead on burst start
    if dt < 0.85:
        fl = (1.0 - dt / 0.85) ** 2
        rr = int(32 + dt * 115)
        gd.ellipse((origin_x - rr, origin_y - rr, origin_x + rr, origin_y + rr), fill=(180, 250, 255, int(210 * fl)))

    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(8))
    canvas.alpha_composite(glow_layer)
    canvas.alpha_composite(sharp_layer)

    # Sleek modern white sans-serif infographic label ("230 DECIBELS") positioned cleanly above the waves
    if callout_label and dt > 0.30:
        la = ease_out((dt - 0.30) / 0.60)
        lx, ly = int(origin_x - 105), 146
        tx, ty = int(origin_x - 52), int(origin_y - 62)
        d = ImageDraw.Draw(canvas, "RGBA")
        # Thin callout line stops cleanly under the label bar (never crossing text)
        bar_y = ly + 42
        ex = tx + (lx - tx) * la
        ey = ty + (bar_y - ty) * la
        d.ellipse((tx - 5, ty - 5, tx + 5, ty + 5), fill=(110, 245, 255, int(255 * la)))
        d.line((tx, ty, ex, ey), fill=(195, 246, 255, int(225 * la)), width=2)
        if la > 0.35:
            ta = int(255 * min(1.0, (la - 0.35) / 0.65))
            pw = max(290, int(len(callout_label) * 26) + 56)
            d.rounded_rectangle((lx - pw // 2, ly - 48, lx + pw // 2, bar_y), radius=10, fill=(3, 18, 28, int(205 * ta / 255)), outline=(56, 232, 255, int(170 * ta / 255)), width=2)
            d.text((lx, ly - 10), callout_label.upper(), font=get_font(36, bold=True), fill=(248, 253, 255, ta), anchor="ms")
            if sub_label:
                d.text((lx, ly + 22), sub_label, font=get_font(15, bold=False), fill=(158, 224, 238, ta), anchor="ms")


def draw_bubbles(canvas, origin_x, origin_y, t, burst_start):
    """Animated stream of scuba tank air bubbles rising continuously (denser on recoil)."""
    d = ImageDraw.Draw(canvas, "RGBA")
    r = random.Random(2026)
    count = 34 if t >= burst_start else 18
    for k in range(count):
        period = r.uniform(1.6, 3.0)
        age = (t + k * 0.14) % period
        prog = age / period
        speed_y = 210 + r.uniform(-30, 50)
        bx = origin_x + math.sin(age * 4.2 + k) * (8 + prog * 18) + (prog * r.uniform(-22, 18))
        by = origin_y - prog * speed_y
        if by < 0 or by > H:
            continue
        rad = (3.0 + r.uniform(0, 6.0)) * (0.55 + 0.7 * prog)
        al = int(195 * (1.0 - prog * 0.75))
        d.ellipse((bx - rad, by - rad, bx + rad, by + rad), outline=(195, 245, 255, al), width=2, fill=(100, 210, 235, al // 4))
        d.ellipse((bx - rad * 0.45, by - rad * 0.45, bx - rad * 0.1, by - rad * 0.1), fill=(255, 255, 255, al))


# ---------------------------------------------------------------------------
# Public animated scene renderers -> frame(t, dur) -> PIL RGB Image
# ---------------------------------------------------------------------------

def make_scene_renderer(template, scene):
    tpl = (template or "encounter_sonar").lower().strip()
    callout = str(scene.get("callout_label") or scene.get("on_screen_text") or "").strip()
    sub_label = str(scene.get("sub_label") or "").strip()
    items = scene.get("items") or []
    particles = make_particles(seed=int(scene.get("scene_number") or 1) * 31 + 5, count=62)

    if tpl == "encounter_sonar":
        bg = make_ocean_bg(deep_dark=False)
        whale_body = get_sperm_whale_body(xray=False)
        whale_tail = get_sperm_whale_tail(xray=False)
        diver = get_scuba_diver()
        label = callout or "230 DECIBELS"
        sub = sub_label or "ECHOLOCATION CLICK PEAK"

        def render(t, dur):
            burst_t = min(2.4, dur * 0.30)
            frame = draw_volumetric_rays(bg.copy().convert("RGBA"), t, intensity=1.0)
            draw_rippling_surface(frame, t)
            frame = draw_particles(frame, particles, t)

            # Sperm whale glides smoothly from right side toward diver
            glide = ease_out(min(1.0, t / max(1.8, burst_t + 0.6)))
            wx = W + 60 - glide * 775 + math.sin(t * 0.9) * 6
            wy = 225 + math.sin(t * 0.85) * 14
            draw_whale_with_fluke(frame, whale_body, whale_tail, wx, wy, t, scale=0.96)

            # Scuba diver floats left facing right, recoils backward smoothly on sonar hit
            recoil_raw = max(0.0, t - burst_t)
            recoil = ease_out(min(1.0, recoil_raw / 0.55)) * math.exp(-recoil_raw * 0.38) * 1.15 + (0.28 * ease_out(min(1.0, recoil_raw / 1.4)))
            dx = 152 - recoil * 44
            dy = 288 + math.sin(t * 1.35) * 10
            d_tilt = recoil * 11.0 + math.sin(t * 1.1) * 2.5
            div_rot = diver.rotate(d_tilt, resample=Image.BICUBIC, expand=True)
            frame.alpha_composite(div_rot, (int(dx), int(dy - (div_rot.height - diver.height) * 0.5)))

            # Rising air bubbles from diver scuba tank
            draw_bubbles(frame, dx + 148, dy + 32, t, burst_t)

            # Sonar burst + cyan energy streaks + callout label
            sonar_x = wx + 28
            sonar_y = wy + 104
            draw_sonar_burst(frame, sonar_x, sonar_y, t, burst_t, label, sub)

            # Subtle impact micro-shake on sonar blast
            if 0.0 <= recoil_raw < 0.35:
                amp = int((1.0 - recoil_raw / 0.35) * 6)
                ox = int(math.sin(recoil_raw * 85) * amp)
                oy = int(math.cos(recoil_raw * 72) * amp * 0.7)
                frame = frame.transform(frame.size, Image.AFFINE, (1, 0, ox, 0, 1, oy))
            return frame.convert("RGB")

        return render

    if tpl == "xray_anatomy":
        bg = make_ocean_bg(deep_dark=True)
        whale_x = get_sperm_whale_body(xray=True)
        tail_x = get_sperm_whale_tail(xray=True)

        def render(t, dur):
            frame = draw_volumetric_rays(bg.copy().convert("RGBA"), t, intensity=0.45)
            frame = draw_particles(frame, particles, t)
            d = ImageDraw.Draw(frame, "RGBA")
            # Subtle blueprint grid
            for gx in range(0, W, 64):
                d.line((gx, 0, gx, H), fill=(34, 211, 238, 18), width=1)
            for gy in range(0, H, 64):
                d.line((0, gy, W, gy), fill=(34, 211, 238, 18), width=1)

            wx, wy = 240, 215 + math.sin(t * 0.9) * 8
            draw_whale_with_fluke(frame, whale_x, tail_x, wx, wy, t, scale=0.96)

            # Smooth vertical cyan X-ray scanline sweep
            scan_x = int(200 + ((t * 145) % 860))
            sg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            sd = ImageDraw.Draw(sg, "RGBA")
            sd.line((scan_x, 150, scan_x, 540), fill=(56, 238, 255, 165), width=4)
            sg = sg.filter(ImageFilter.GaussianBlur(5))
            frame.alpha_composite(sg)
            ImageDraw.Draw(frame, "RGBA").line((scan_x, 150, scan_x, 540), fill=(220, 252, 255, 220), width=1)

            # Animated anatomy callout lines
            pts = items[:3] if items else [
                {"label": "SPERMACETI ORGAN", "note": "Focuses 230 dB clicks"},
                {"label": "LARGEST BRAIN", "note": "Up to 8 kg mass"},
                {"label": "RIBCAGE & LUNGS", "note": "Collapses under pressure"},
            ]
            anchors = [
                (385, 305, 220, 170, 200),
                (522, 318, 600, 170, 200),
                (675, 360, 860, 505, 474),
            ]
            dd = ImageDraw.Draw(frame, "RGBA")
            for k, it in enumerate(pts):
                la = ease_out((t - 0.45 - k * 0.55) / 0.65)
                if la <= 0:
                    continue
                px, py, lx, ly, line_y = anchors[k]
                ex = px + (lx - px) * la
                ey = py + (line_y - py) * la
                dd.ellipse((px - 5, py - 5, px + 5, py + 5), fill=(120, 245, 255, int(255 * la)))
                dd.line((px, py, ex, ey), fill=(120, 245, 255, int(215 * la)), width=2)
                if la > 0.5:
                    ta = int(255 * (la - 0.5) * 2)
                    dd.line((lx - 88, line_y, lx + 88, line_y), fill=(56, 232, 255, int(190 * la)), width=2)
                    dd.text((lx, ly - 6), str(it.get("label", ""))[:22].upper(), font=get_font(20), fill=(245, 252, 255, ta), anchor="ms")
                    note = str(it.get("note", ""))[:28]
                    if note:
                        dd.text((lx, ly + 17), note, font=get_font(15, bold=False), fill=(120, 225, 240, ta), anchor="ms")
            return frame.convert("RGB")

        return render

    if tpl == "scale_comparison":
        bg = make_ocean_bg(deep_dark=False)
        whale_b = get_sperm_whale_body(xray=False)
        whale_t = get_sperm_whale_tail(xray=False)
        diver = get_scuba_diver()
        label = callout or "16 TO 20 METERS"
        sub = sub_label or "ADULT SPERM WHALE vs 1.8m DIVER"

        def render(t, dur):
            frame = draw_volumetric_rays(bg.copy().convert("RGBA"), t, intensity=0.65)
            frame = draw_particles(frame, particles, t)
            d = ImageDraw.Draw(frame, "RGBA")
            # Horizontal scale grid & dimension line
            for gx in range(90, W - 80, 95):
                d.line((gx, 165, gx, 520), fill=(80, 190, 210, 24), width=1)
            prog = ease_out(t / 1.4)
            wx = 290 + (1 - prog) * 140
            draw_whale_with_fluke(frame, whale_b, whale_t, wx, 215 + math.sin(t * 0.8) * 6, t, scale=0.92)
            # Tiny accurately scaled diver floating beside head
            tiny_div = diver.resize((88, 51), Image.BICUBIC)
            frame.alpha_composite(tiny_div, (148, 325 + int(math.sin(t * 1.4) * 5)))

            # Glowing cyan scale ruler line
            dd = ImageDraw.Draw(frame, "RGBA")
            rx0, rx1 = int(wx + 24), int(wx + 24 + 800 * prog)
            dd.line((rx0, 495, rx1, 495), fill=(86, 232, 255, 225), width=3)
            dd.line((rx0, 482, rx0, 508), fill=(86, 232, 255, 225), width=3)
            if prog > 0.85:
                dd.line((rx1, 482, rx1, 508), fill=(86, 232, 255, 225), width=3)
            dd.text((192, 405), "1.8 m", font=get_font(20), fill=(245, 252, 255, int(235 * prog)), anchor="ms")
            dd.text(((rx0 + rx1) // 2, 476), label.upper(), font=get_font(28), fill=(245, 252, 255, int(255 * prog)), anchor="ms")
            if sub:
                dd.text(((rx0 + rx1) // 2, 526), sub, font=get_font(16, bold=False), fill=(150, 220, 236, int(220 * prog)), anchor="ms")
            return frame.convert("RGB")

        return render

    if tpl == "ship_incident":
        bg = make_ocean_bg(deep_dark=True)
        ship = get_whaling_ship()
        tail = get_sperm_whale_tail(xray=False)
        label = callout or "NOVEMBER 1820"
        sub = sub_label or "THE WHALING SHIP ESSEX"

        def render(t, dur):
            frame = draw_volumetric_rays(bg.copy().convert("RGBA"), t, intensity=0.55)
            # Soft pale moon glow
            mg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            md = ImageDraw.Draw(mg, "RGBA")
            md.ellipse((930, 88, 1020, 178), fill=(220, 240, 250, 210))
            md.ellipse((870, 28, 1080, 238), fill=(150, 220, 240, 48))
            frame.alpha_composite(mg.filter(ImageFilter.GaussianBlur(10)))
            frame = draw_particles(frame, particles, t)

            # Back wave layer
            d = ImageDraw.Draw(frame, "RGBA")
            pts_b = [(0, H)]
            for x in range(0, W + 32, 32):
                y = 435 + math.sin(x * 0.011 + t * 1.1) * 14 + math.cos(x * 0.02 - t * 0.7) * 6
                pts_b.append((x, y))
            pts_b.append((W, H))
            d.polygon(pts_b, fill=(8, 30, 44, 235))

            # Rocking 1820 wooden whaling ship
            impact = ease_out(min(1.0, max(0.0, t - dur * 0.35) / 0.8))
            tilt = math.sin(t * 1.15) * 3.0 + impact * 10.5
            ship_rot = ship.rotate(tilt, resample=Image.BICUBIC, expand=True)
            sx = 310 - impact * 16
            sy = 212 + math.sin(t * 1.0) * 6 + impact * 18
            frame.alpha_composite(ship_rot, (int(sx), int(sy)))

            # Massive twin-lobe whale tail fluke rising upright beside ship on impact
            rise = ease_out(min(1.0, max(0.0, t - dur * 0.20) / 1.1))
            t_rot = tail.resize((270, 270), Image.BICUBIC).rotate(90 + math.sin(t * 1.3) * 5, resample=Image.BICUBIC, expand=True)
            frame.alpha_composite(t_rot, (int(745), int(475 - rise * 235)))

            # Front dark wave layer
            d2 = ImageDraw.Draw(frame, "RGBA")
            pts_f = [(0, H)]
            for x in range(0, W + 32, 32):
                y = 468 + math.sin(x * 0.015 - t * 1.4) * 13
                pts_f.append((x, y))
            pts_f.append((W, H))
            d2.polygon(pts_f, fill=(3, 14, 22, 245))
            d2.line(pts_f[1:-1], fill=(100, 200, 220, 75), width=2)

            # Callout label
            la = ease_out(t / 0.9)
            d2.text((195, 190), label.upper(), font=get_font(34), fill=(248, 252, 255, int(250 * la)), anchor="ls")
            if sub:
                d2.text((195, 222), sub, font=get_font(17, bold=False), fill=(230, 120, 126, int(230 * la)), anchor="ls")
            return frame.convert("RGB")

        return render

    if tpl == "infographic_card":
        bg = make_ocean_bg(deep_dark=True)
        label = callout or str(scene.get("on_screen_text") or "KEY FACT")
        sub = sub_label or str(scene.get("chapter_label") or "")

        def render_card(t, dur):
            frame = draw_volumetric_rays(bg.copy().convert("RGBA"), t, intensity=0.65)
            frame = draw_particles(frame, particles, t)
            d = ImageDraw.Draw(frame, "RGBA")
            # Subtle blueprint geometric rings
            cx, cy = W // 2, H // 2
            for k in range(3):
                rr = int(165 + k * 78 + (t * 14) % 78)
                al = max(12, 72 - k * 20)
                d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(56, 232, 255, al), width=2)
            a = ease_out(t / 0.85)
            if items:
                card = (140, 170, W - 140, 520)
                d.rounded_rectangle(card, radius=18, fill=(4, 18, 28, 210), outline=(56, 232, 255, int(155 * a)), width=2)
                d.text((cx, 224), label.upper()[:34], font=get_font(34), fill=(248, 252, 255, int(255 * a)), anchor="ms")
                if sub:
                    d.text((cx, 254), sub.upper()[:46], font=get_font(16, bold=False), fill=(132, 228, 242, int(225 * a)), anchor="ms")
                count = min(4, len(items))
                row_h = min(56, 210 // max(1, count))
                sy = 290
                for k, it in enumerate(items[:count]):
                    ga = ease_out((t - 0.28 - k * 0.22) / 0.55)
                    if ga <= 0:
                        continue
                    yy = sy + k * row_h
                    lbl = str(it.get("label", ""))[:32]
                    note = str(it.get("note", ""))[:34]
                    d.rounded_rectangle((190, yy, W - 190, yy + row_h - 10), radius=10, fill=(8, 30, 44, int(215 * ga)), outline=(56, 232, 255, int(110 * ga)), width=1)
                    d.text((216, yy + (row_h - 10) // 2), lbl, font=get_font(20), fill=(242, 250, 255, int(255 * ga)), anchor="lm")
                    if note:
                        d.text((W - 216, yy + (row_h - 10) // 2), note, font=get_font(17, bold=False), fill=(132, 228, 242, int(235 * ga)), anchor="rm")
            else:
                cw = min(900, max(440, int(len(label) * 32) + 120))
                d.rounded_rectangle((cx - cw // 2, 235, cx + cw // 2, 430), radius=18, fill=(4, 18, 28, 210), outline=(56, 232, 255, int(175 * a)), width=2)
                d.text((cx, 326), label.upper()[:28], font=get_font(48 if len(label) <= 18 else 36), fill=(248, 252, 255, int(255 * a)), anchor="ms")
                uw = int((cw - 120) * a)
                d.line((cx - uw // 2, 355, cx + uw // 2, 355), fill=(56, 232, 255, int(225 * a)), width=3)
                if sub:
                    d.text((cx, 392), sub.upper()[:46], font=get_font(20, bold=False), fill=(158, 224, 238, int(235 * a)), anchor="ms")
            return frame.convert("RGB")

        return render_card

    # deep_dive fallback template
    bg = make_ocean_bg(deep_dark=True)
    whale_b = get_sperm_whale_body(xray=False)
    whale_t = get_sperm_whale_tail(xray=False)
    full_whale = Image.new("RGBA", (920, 340), (0, 0, 0, 0))
    draw_whale_with_fluke(full_whale, whale_b, whale_t, 12, 20, 0.0, scale=0.96)
    label = callout or "2,000 METERS"
    sub = sub_label or "THE MIDNIGHT ZONE"

    def render_dive(t, dur):
        p = t / max(0.1, dur)
        frame = draw_volumetric_rays(bg.copy().convert("RGBA"), t, intensity=max(0.12, 0.75 * (1.0 - p)))
        frame = draw_particles(frame, particles, t)
        # Vertical diving full whale silhouette with tail fluke
        wt = full_whale.resize((690, 255), Image.BICUBIC).rotate(48 + math.sin(t * 1.1) * 2.5, resample=Image.BICUBIC, expand=True)
        wy = int(10 + p * 145)
        frame.alpha_composite(wt, (295, wy))

        # Scrolling vertical depth scale meter on right (ticks clipped inside bar)
        d = ImageDraw.Draw(frame, "RGBA")
        rx = W - 125
        d.line((rx, 110, rx, 560), fill=(94, 220, 240, 140), width=2)
        depth_m = int(p * 2000)
        off = int((t * 38) % 45)
        for yy in range(110, 561, 45):
            ty = yy + off
            if ty <= 560:
                d.line((rx - 14, ty, rx, ty), fill=(120, 232, 248, 125), width=2)
        d.rounded_rectangle((rx - 170, 310, rx - 18, 360), radius=8, fill=(4, 18, 28, 215), outline=(56, 232, 255, 210), width=2)
        d.text((rx - 94, 335), f"{depth_m:,} M", font=get_font(26), fill=(240, 252, 255, 250), anchor="mm")
        d.text((92, 200), label.upper(), font=get_font(38), fill=(248, 252, 255, 240), anchor="ls")
        if sub:
            d.text((92, 234), sub, font=get_font(18, bold=False), fill=(128, 228, 242, 225), anchor="ls")
        return frame.convert("RGB")

    return render_dive


def render_motion_scene(template, scene, dur, out_mp4):
    """Render a full 24fps H.264 clip (video only) for the given template."""
    render_fn = make_scene_renderer(template, scene)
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
