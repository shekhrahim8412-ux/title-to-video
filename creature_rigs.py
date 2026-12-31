"""Studio-grade stylized 2D flat-vector SVG rigs (normal + glowing cyan X-ray modes).

All rigs face LEFT (head on left, tail/fluke on right) on a 760x300 body canvas +
separate 180x180 articulated tail canvas (except giant_squid, which uses animated arms).
Rasterized cleanly once via rsvg-convert and cached in memory.
"""
import os
import subprocess
from PIL import Image

_sprite_cache = {}

ALL_SUBJECTS = {"sperm_whale", "great_white_shark", "saltwater_crocodile", "orca", "giant_squid", "generic"}

# Exact (body_end_x, body_center_y_ratio, tail_overlap_px) on 760x300 body canvas
TAIL_JOINTS = {
    "sperm_whale": (746, 141 / 300.0, 10),
    "great_white_shark": (720, 152 / 300.0, 12),
    "saltwater_crocodile": (730, 161 / 300.0, 18),
    "orca": (738, 154 / 300.0, 12),
}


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
# 1. SPERM WHALE
# ---------------------------------------------------------------------------

def _sperm_whale_body(xray=False):
    if xray:
        svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 300">
  <defs>
    <linearGradient id="xg" x1="0" y1="0" x2="1" y2="0.2">
      <stop offset="0%" stop-color="#0d3544" stop-opacity="0.72"/>
      <stop offset="100%" stop-color="#04151e" stop-opacity="0.46"/>
    </linearGradient>
    <radialGradient id="organ" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0%" stop-color="#a8fbff" stop-opacity="0.95"/>
      <stop offset="55%" stop-color="#22d3ee" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="#0891b2" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="brain" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0%" stop-color="#fef08a" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="#0891b2" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <path d="M52,66 C88,46 188,36 300,39 C365,41 428,46 472,49 C492,38 510,36 525,46 C540,56 565,58 592,66 C638,80 688,108 746,128 L746,154 C688,176 626,198 566,204 C488,214 398,212 315,204 C288,201 268,195 256,190 L132,193 C106,193 90,185 88,174 C92,167 108,166 135,169 L246,172 C192,174 114,174 68,162 C40,154 24,132 24,106 C24,84 35,74 52,66 Z"
        fill="url(#xg)" stroke="#38e8ff" stroke-width="2.5" stroke-opacity="0.9"/>
  <ellipse cx="152" cy="96" rx="108" ry="38" fill="url(#organ)"/>
  <path d="M56,96 C92,68 205,64 252,92 C230,118 112,126 56,96 Z" fill="#22d3ee" fill-opacity="0.22" stroke="#7ef9ff" stroke-width="2"/>
  <ellipse cx="115" cy="136" rx="48" ry="13" fill="#22d3ee" fill-opacity="0.28" stroke="#67e8f9" stroke-width="1.5"/>
  <ellipse cx="182" cy="139" rx="34" ry="11" fill="#22d3ee" fill-opacity="0.24" stroke="#67e8f9" stroke-width="1.4"/>
  <ellipse cx="294" cy="108" rx="32" ry="26" fill="url(#brain)"/>
  <ellipse cx="294" cy="108" rx="22" ry="17" fill="#fde047" fill-opacity="0.45" stroke="#fef08a" stroke-width="1.8"/>
  <path d="M312,108 C395,104 495,112 588,124 C645,131 698,136 742,141" fill="none" stroke="#99f6e4" stroke-width="5" stroke-linecap="round" stroke-dasharray="14 6"/>
  <g stroke="#22d3ee" stroke-width="3" fill="none" stroke-linecap="round" stroke-opacity="0.88">
    <path d="M352,106 Q364,152 346,192"/><path d="M380,106 Q394,154 374,196"/>
    <path d="M408,108 Q422,155 404,196"/><path d="M436,110 Q450,154 434,194"/>
    <path d="M464,113 Q476,152 462,190"/><path d="M492,116 Q502,149 489,184"/>
    <path d="M520,119 Q528,146 516,178"/><path d="M548,122 Q554,143 544,172"/>
  </g>
  <path d="M268,186 L96,184" stroke="#a5f3fc" stroke-width="5" stroke-linecap="round"/>
  <g fill="#e0f2fe"><polygon points="108,181 112,172 116,181"/><polygon points="124,181 128,172 132,181"/><polygon points="140,181 144,172 148,181"/><polygon points="156,181 160,172 164,181"/><polygon points="172,181 176,172 180,181"/><polygon points="188,181 192,172 196,181"/></g>
  <path d="M326,182 C336,216 364,238 386,232 C398,228 388,200 368,184 Z" fill="#0b2e3d" fill-opacity="0.7" stroke="#22d3ee" stroke-width="2"/>
  <line x1="342" y1="190" x2="375" y2="222" stroke="#67e8f9" stroke-width="2.2"/>
</svg>"""
        return _svg_to_rgba("sw_body_x", svg, 760, 300)
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 300">
  <defs>
    <linearGradient id="wb" x1="0.15" y1="0" x2="0.6" y2="1">
      <stop offset="0%" stop-color="#3c5d6f"/><stop offset="35%" stop-color="#223b4a"/><stop offset="100%" stop-color="#0b1720"/>
    </linearGradient>
    <linearGradient id="wrim" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#7ef9ff" stop-opacity="0.85"/><stop offset="40%" stop-color="#67b8cc" stop-opacity="0.45"/><stop offset="100%" stop-color="#224a5e" stop-opacity="0.12"/>
    </linearGradient>
  </defs>
  <path d="M52,66 C88,46 188,36 300,39 C365,41 428,46 472,49 C492,38 510,36 525,46 C540,56 565,58 592,66 C638,80 688,108 746,128 L746,154 C688,176 626,198 566,204 C488,214 398,212 315,204 C288,201 268,195 256,190 L246,174 C192,175 114,174 68,162 C40,154 24,132 24,106 C24,84 35,74 52,66 Z" fill="url(#wb)"/>
  <path d="M52,66 C88,46 188,36 300,39 C365,41 428,46 472,49 C492,38 510,36 525,46 C540,56 565,58 592,66 C638,80 688,108 746,128" fill="none" stroke="url(#wrim)" stroke-width="4" stroke-linecap="round"/>
  <path d="M40,92 C72,62 178,52 278,56 C240,80 120,96 40,92 Z" fill="#5b8b9e" fill-opacity="0.22"/>
  <path d="M268,186 L126,193 C102,193 88,184 86,175 C94,167 116,168 148,171 L262,174 Z" fill="#132631" stroke="#2c4e60" stroke-width="1.5"/>
  <g fill="#cfe6ed" fill-opacity="0.88"><polygon points="104,172 108,164 112,172"/><polygon points="118,172 122,164 126,172"/><polygon points="132,172 136,165 140,172"/><polygon points="146,172 150,165 154,172"/><polygon points="160,173 164,166 168,173"/><polygon points="174,173 178,167 182,173"/><polygon points="188,173 192,168 196,173"/></g>
  <g stroke="#0e1e28" stroke-width="2.4" fill="none" stroke-opacity="0.62" stroke-linecap="round">
    <path d="M350,86 C375,112 372,148 358,178"/><path d="M388,82 C414,110 412,148 398,178"/>
    <path d="M428,84 C450,112 448,146 436,174"/><path d="M468,90 C486,114 484,142 474,168"/>
    <path d="M510,96 C524,118 524,142 514,164"/><path d="M556,106 C566,124 566,142 558,158"/>
  </g>
  <g stroke="#82abb8" stroke-width="1.4" fill="none" stroke-opacity="0.34" stroke-linecap="round"><path d="M98,108 L136,114"/><path d="M112,126 L154,118"/><path d="M172,94 L208,102"/></g>
  <ellipse cx="268" cy="148" rx="6.5" ry="4.5" fill="#071017"/><circle cx="266" cy="147" r="2.1" fill="#aef7ff"/>
  <path d="M322,174 C332,212 362,238 386,232 C402,226 392,196 368,176 Z" fill="#162b38" stroke="#3c6274" stroke-width="1.6"/>
</svg>"""
    return _svg_to_rgba("sw_body", svg, 760, 300)


def _whale_fluke(xray=False, color="#1b3240", color2="#0b1720", stroke="#4c7a8e"):
    if xray:
        svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 180">
  <path d="M4,90 C46,72 108,34 156,14 C168,10 174,18 166,34 C150,62 128,78 118,90 C128,102 150,118 166,146 C174,162 168,170 156,166 C108,146 46,108 4,90 Z" fill="#082836" fill-opacity="0.65" stroke="#38e8ff" stroke-width="2.4"/>
  <line x1="10" y1="90" x2="118" y2="90" stroke="#99f6e4" stroke-width="3" stroke-dasharray="10 6"/>
</svg>"""
        return _svg_to_rgba("wf_x", svg, 180, 180)
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 180">
  <defs><linearGradient id="tg" x1="0" y1="0" x2="1" y2="0.5"><stop offset="0%" stop-color="{color}"/><stop offset="100%" stop-color="{color2}"/></linearGradient></defs>
  <path d="M4,90 C46,72 108,34 156,14 C168,10 174,18 166,34 C150,62 128,78 118,90 C128,102 150,118 166,146 C174,162 168,170 156,166 C108,146 46,108 4,90 Z" fill="url(#tg)" stroke="{stroke}" stroke-width="2" stroke-opacity="0.68"/>
</svg>"""
    return _svg_to_rgba(f"wf_{color.strip('#')}", svg, 180, 180)


# ---------------------------------------------------------------------------
# 2. GREAT WHITE SHARK
# ---------------------------------------------------------------------------

def _shark_body(xray=False):
    if xray:
        svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 300">
  <defs>
    <radialGradient id="amp" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0%" stop-color="#67e8f9" stop-opacity="0.9"/><stop offset="100%" stop-color="#0891b2" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <path d="M24,152 C74,116 184,96 312,96 L354,18 C382,42 394,76 410,98 C516,104 612,124 720,142 L720,162 C618,178 524,196 420,204 L402,226 L362,208 C316,214 252,216 196,210 L248,268 C212,262 184,234 166,204 C112,196 58,176 24,152 Z"
        fill="#072230" fill-opacity="0.68" stroke="#38e8ff" stroke-width="2.5"/>
  <!-- Ampullae electro-sensory nose glow -->
  <ellipse cx="78" cy="148" rx="46" ry="26" fill="url(#amp)"/>
  <!-- Jaw cartilage + serrated teeth -->
  <path d="M98,170 C138,164 176,166 198,178 C172,192 132,192 98,170 Z" fill="#0d3544" stroke="#7ef9ff" stroke-width="2"/>
  <g fill="#f0fdfa"><polygon points="112,172 117,183 122,171"/><polygon points="126,170 131,182 136,170"/><polygon points="140,170 145,182 150,170"/><polygon points="154,171 159,182 164,172"/><polygon points="168,173 172,182 177,174"/></g>
  <!-- Cartilage spine & gill arches -->
  <path d="M180,144 C320,136 520,142 712,152" fill="none" stroke="#99f6e4" stroke-width="5" stroke-dasharray="12 6"/>
  <g stroke="#22d3ee" stroke-width="3" fill="none"><path d="M210,124 Q224,158 212,194"/><path d="M234,120 Q248,158 236,196"/><path d="M258,118 Q272,158 260,196"/><path d="M282,118 Q296,158 284,196"/><path d="M306,118 Q320,158 308,196"/></g>
  <circle cx="118" cy="136" r="8" fill="#fde047"/>
</svg>"""
        return _svg_to_rgba("sh_body_x", svg, 760, 300)
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 300">
  <defs>
    <linearGradient id="sg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#476170"/><stop offset="52%" stop-color="#283d4a"/><stop offset="100%" stop-color="#14222c"/>
    </linearGradient>
    <linearGradient id="sbel" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#b8cad3" stop-opacity="0.9"/><stop offset="100%" stop-color="#6b8594" stop-opacity="0.85"/>
    </linearGradient>
  </defs>
  <!-- Torpedo body + iconic tall dorsal fin -->
  <path d="M24,152 C74,116 184,96 312,96 L354,18 C382,42 394,76 410,98 C516,104 612,124 720,142 L720,162 C618,178 524,196 420,204 C346,216 246,218 166,204 C112,196 58,176 24,152 Z" fill="url(#sg)"/>
  <!-- Pale countershading belly -->
  <path d="M28,154 C92,166 198,176 312,172 C432,168 572,164 718,154 L718,162 C618,178 524,196 420,204 C346,216 246,218 166,204 C112,196 58,176 28,154 Z" fill="url(#sbel)"/>
  <!-- Rim light -->
  <path d="M24,152 C74,116 184,96 312,96 L354,18 C382,42 394,76 410,98 C516,104 612,124 720,142" fill="none" stroke="#85d7e8" stroke-width="3.2" stroke-opacity="0.72" stroke-linecap="round"/>
  <!-- 5 Gill slits -->
  <g stroke="#0e1a22" stroke-width="3" fill="none" stroke-linecap="round"><path d="M214,132 Q222,158 214,180"/><path d="M234,130 Q242,158 234,182"/><path d="M254,129 Q262,158 254,182"/><path d="M274,129 Q282,158 274,182"/><path d="M294,130 Q302,158 294,182"/></g>
  <!-- Open menacing mouth + white triangular teeth -->
  <path d="M88,168 C118,164 152,168 176,180 C148,188 114,186 88,168 Z" fill="#080f14"/>
  <g fill="#f1f5f9"><polygon points="98,170 103,179 108,169"/><polygon points="110,168 115,178 120,168"/><polygon points="122,168 127,178 132,169"/><polygon points="136,169 141,179 146,171"/><polygon points="150,171 154,180 159,173"/></g>
  <!-- Iconic black shark eye with cyan glint -->
  <circle cx="114" cy="136" r="6" fill="#060c10"/><circle cx="112" cy="134" r="2" fill="#9ff7ff"/>
  <!-- Long pectoral fin -->
  <path d="M226,186 L268,274 C232,262 198,236 178,194 Z" fill="#223642" stroke="#53788a" stroke-width="1.5"/>
  <!-- Pelvic & anal tiny fins -->
  <path d="M402,196 L422,226 L444,200 Z" fill="#253945"/>
</svg>"""
    return _svg_to_rgba("sh_body", svg, 760, 300)


def _shark_tail(xray=False):
    if xray:
        svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 180">
  <path d="M4,90 L124,14 C132,32 108,68 94,90 C110,112 126,144 118,164 L4,90 Z" fill="#072230" fill-opacity="0.65" stroke="#38e8ff" stroke-width="2.4"/>
  <line x1="10" y1="90" x2="112" y2="28" stroke="#99f6e4" stroke-width="3" stroke-dasharray="10 6"/>
</svg>"""
        return _svg_to_rgba("sh_tail_x", svg, 180, 180)
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 180">
  <path d="M4,90 L124,14 C132,32 108,68 94,90 C110,112 126,144 118,164 L4,90 Z" fill="#243844" stroke="#6290a6" stroke-width="1.8" stroke-opacity="0.72"/>
</svg>"""
    return _svg_to_rgba("sh_tail", svg, 180, 180)


# ---------------------------------------------------------------------------
# 3. SALTWATER CROCODILE
# ---------------------------------------------------------------------------

def _croc_body(xray=False):
    if xray:
        svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 300">
  <path d="M22,162 C68,144 166,138 232,124 C258,118 286,126 312,130 C414,124 548,128 730,148 L730,174 C558,186 414,192 296,192 L248,194 C168,194 74,188 22,174 Z"
        fill="#082820" fill-opacity="0.7" stroke="#38f2c8" stroke-width="2.5"/>
  <!-- Skull & spine -->
  <path d="M28,164 L236,154 C350,148 530,152 720,160" fill="none" stroke="#a7f3d0" stroke-width="5" stroke-dasharray="14 6"/>
  <!-- Interlocking jaw teeth -->
  <g fill="#fef08a"><polygon points="48,166 53,154 58,166"/><polygon points="74,166 79,153 84,166"/><polygon points="104,165 109,152 114,165"/><polygon points="134,164 139,152 144,164"/><polygon points="164,164 169,153 174,164"/><polygon points="194,164 199,154 204,164"/></g>
  <!-- Armored dorsal scutes -->
  <g fill="#22d3ee" fill-opacity="0.45"><polygon points="320,128 338,114 356,128"/><polygon points="374,126 394,112 414,126"/><polygon points="432,126 452,112 472,126"/><polygon points="492,128 510,115 528,128"/><polygon points="552,131 568,118 584,131"/></g>
  <!-- Ribcage -->
  <g stroke="#2dd4bf" stroke-width="3" fill="none"><path d="M350,142 Q358,166 346,188"/><path d="M390,142 Q398,166 386,188"/><path d="M430,142 Q438,166 426,188"/><path d="M470,144 Q478,166 466,186"/><path d="M510,146 Q518,166 506,184"/></g>
  <!-- Muscular jaw pressure glow -->
  <circle cx="242" cy="146" r="18" fill="#fbbf24" fill-opacity="0.55" stroke="#fef08a" stroke-width="2"/>
  <path d="M320,184 L300,236 L262,240" fill="none" stroke="#38f2c8" stroke-width="6" stroke-linecap="round"/>
  <path d="M538,180 L554,234 L594,238" fill="none" stroke="#38f2c8" stroke-width="6" stroke-linecap="round"/>
</svg>"""
        return _svg_to_rgba("cr_body_x", svg, 760, 300)
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 300">
  <defs>
    <linearGradient id="cg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#3c5446"/><stop offset="55%" stop-color="#22362c"/><stop offset="100%" stop-color="#0f1c16"/>
    </linearGradient>
  </defs>
  <!-- Long armored saltwater croc body -->
  <path d="M22,162 C68,144 166,138 232,124 C258,118 286,126 312,130 C414,124 548,128 730,148 L730,174 C558,186 414,192 296,192 L248,194 C168,194 74,188 22,174 Z" fill="url(#cg)"/>
  <!-- Pale armored belly -->
  <path d="M30,176 C128,184 260,188 414,186 C546,184 646,178 728,170 L728,174 C558,186 414,192 296,192 L248,194 C168,194 74,188 30,176 Z" fill="#6f806e" fill-opacity="0.65"/>
  <!-- Raised dorsal osteoderm armor ridges -->
  <g fill="#192820" stroke="#6aa688" stroke-width="1.3" stroke-opacity="0.7">
    <polygon points="316,130 334,114 352,130"/><polygon points="366,128 386,112 406,128"/><polygon points="420,127 440,111 460,127"/><polygon points="476,128 494,114 512,128"/><polygon points="530,130 548,117 566,130"/><polygon points="586,134 602,122 618,136"/><polygon points="640,139 654,128 668,142"/>
  </g>
  <!-- Rim light -->
  <path d="M22,162 C68,144 166,138 232,124 C258,118 286,126 312,130" fill="none" stroke="#85e0b8" stroke-width="3" stroke-opacity="0.72" stroke-linecap="round"/>
  <!-- Jaw line + deadly interlocking teeth -->
  <path d="M28,169 L246,166" stroke="#0b1410" stroke-width="4"/>
  <g fill="#f0f7e6"><polygon points="44,167 49,179 54,167"/><polygon points="64,168 69,157 74,168"/><polygon points="88,167 93,179 98,167"/><polygon points="112,168 117,156 122,168"/><polygon points="138,167 143,179 148,167"/><polygon points="164,168 169,157 174,168"/><polygon points="190,167 195,178 200,167"/></g>
  <!-- Glowing slit crocodile eye on raised brow -->
  <ellipse cx="242" cy="134" rx="10" ry="7" fill="#eab308"/>
  <rect x="240" y="128" width="4" height="12" rx="2" fill="#070d0a"/>
  <!-- Powerful clawed legs tucked slightly for swimming -->
  <path d="M312,182 L286,232 L254,242 L262,250 L300,240 L334,186 Z" fill="#182720" stroke="#53826b" stroke-width="1.3"/>
  <path d="M524,178 L544,230 L584,240 L588,230 L558,220 L548,176 Z" fill="#182720" stroke="#53826b" stroke-width="1.3"/>
</svg>"""
    return _svg_to_rgba("cr_body", svg, 760, 300)


def _croc_tail(xray=False):
    if xray:
        svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 180">
  <path d="M4,80 L170,94 L4,110 Z" fill="#082820" fill-opacity="0.7" stroke="#38f2c8" stroke-width="2.4"/>
  <line x1="10" y1="95" x2="156" y2="95" stroke="#a7f3d0" stroke-width="3" stroke-dasharray="10 6"/>
</svg>"""
        return _svg_to_rgba("cr_tail_x", svg, 180, 180)
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 180">
  <path d="M4,78 L174,94 L4,112 Z" fill="#21352b" stroke="#6aa688" stroke-width="1.6"/>
  <g fill="#16251d"><polygon points="24,79 38,67 52,82"/><polygon points="62,83 74,71 86,86"/><polygon points="98,86 110,76 122,89"/></g>
</svg>"""
    return _svg_to_rgba("cr_tail", svg, 180, 180)


# ---------------------------------------------------------------------------
# 4. ORCA (KILLER WHALE)
# ---------------------------------------------------------------------------

def _orca_body(xray=False):
    if xray:
        svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 300">
  <defs>
    <radialGradient id="omelon" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0%" stop-color="#a8fbff" stop-opacity="0.9"/><stop offset="100%" stop-color="#0891b2" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="obrain" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0%" stop-color="#fef08a" stop-opacity="0.9"/><stop offset="100%" stop-color="#0891b2" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <path d="M34,158 C68,118 176,92 318,92 L346,6 C362,14 374,60 384,96 C508,100 624,122 738,144 L738,164 C628,184 510,204 396,208 C294,214 166,214 78,194 C44,186 24,172 34,158 Z" fill="#072230" fill-opacity="0.7" stroke="#38e8ff" stroke-width="2.5"/>
  <!-- Echolocation melon glow -->
  <ellipse cx="98" cy="144" rx="44" ry="26" fill="url(#omelon)"/>
  <ellipse cx="102" cy="144" rx="28" ry="15" fill="#22d3ee" fill-opacity="0.24" stroke="#7ef9ff" stroke-width="1.8"/>
  <!-- Brain -->
  <ellipse cx="206" cy="134" rx="28" ry="22" fill="url(#obrain)"/>
  <ellipse cx="206" cy="134" rx="19" ry="14" fill="#fde047" fill-opacity="0.45" stroke="#fef08a" stroke-width="1.8"/>
  <!-- Conical mammal teeth along jaw -->
  <path d="M62,174 L178,176" stroke="#a5f3fc" stroke-width="4" stroke-linecap="round"/>
  <g fill="#f0fdfa"><polygon points="74,173 78,164 82,173"/><polygon points="90,173 94,164 98,173"/><polygon points="106,174 110,165 114,174"/><polygon points="122,174 126,165 130,174"/><polygon points="138,174 142,166 146,174"/></g>
  <!-- Mammal spine & ribcage -->
  <path d="M226,136 C340,128 525,136 732,154" fill="none" stroke="#99f6e4" stroke-width="5" stroke-dasharray="13 6"/>
  <g stroke="#22d3ee" stroke-width="3" fill="none" stroke-linecap="round">
    <path d="M272,134 Q284,168 268,200"/><path d="M304,133 Q316,168 300,202"/>
    <path d="M336,132 Q348,168 332,202"/><path d="M368,132 Q380,167 364,200"/>
    <path d="M400,134 Q410,166 396,196"/><path d="M432,136 Q442,164 428,192"/>
  </g>
  <!-- Rounded paddle pectoral fin bones -->
  <ellipse cx="268" cy="212" rx="44" ry="26" transform="rotate(28 268 212)" fill="#0b2e3d" fill-opacity="0.7" stroke="#38e8ff" stroke-width="2"/>
  <g stroke="#7ef9ff" stroke-width="2.2" stroke-linecap="round">
    <line x1="242" y1="198" x2="288" y2="218"/><line x1="240" y1="204" x2="282" y2="226"/><line x1="248" y1="194" x2="294" y2="210"/>
  </g>
</svg>"""
        return _svg_to_rgba("or_body_x", svg, 760, 300)
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 300">
  <path d="M34,158 C68,118 176,92 318,92 L346,6 C362,14 374,60 384,96 C508,100 624,122 738,144 L738,164 C628,184 510,204 396,208 C294,214 166,214 78,194 C44,186 24,172 34,158 Z" fill="#0d1722" stroke="#67b8cc" stroke-width="2" stroke-opacity="0.6"/>
  <!-- Crisp iconic white belly & flank sweep -->
  <path d="M52,172 C132,190 256,198 378,186 C428,180 462,162 496,158 C462,190 398,204 316,206 C206,210 108,202 52,172 Z" fill="#e6f2f7"/>
  <!-- Iconic white eye patch -->
  <ellipse cx="188" cy="134" rx="44" ry="15" transform="rotate(-10 188 134)" fill="#edf6fa"/>
  <!-- Subtle grey saddle patch behind dorsal fin -->
  <path d="M386,104 C414,104 442,118 462,138 C432,138 408,128 386,104 Z" fill="#708999" fill-opacity="0.55"/>
  <!-- Tiny glint eye -->
  <circle cx="136" cy="148" r="4.5" fill="#050b10"/><circle cx="134" cy="146" r="1.6" fill="#9ff7ff"/>
  <!-- Broad rounded paddle pectoral fin -->
  <ellipse cx="268" cy="212" rx="46" ry="28" transform="rotate(28 268 212)" fill="#0d1722" stroke="#4f7c90" stroke-width="1.5"/>
</svg>"""
    return _svg_to_rgba("or_body", svg, 760, 300)


# ---------------------------------------------------------------------------
# 5. GIANT SQUID
# ---------------------------------------------------------------------------

def _squid_body(xray=False):
    col = "#082838" if xray else "#4e2230"
    stroke = "#38e8ff" if xray else "#c96c7b"
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 300">
  <defs>
    <linearGradient id="sqg" x1="0" y1="0" x2="1" y2="0.4">
      <stop offset="0%" stop-color="{'#0d3d52' if xray else '#783448'}"/>
      <stop offset="100%" stop-color="{col}"/>
    </linearGradient>
  </defs>
  <!-- Flowing arms & long tentacles (extending LEFT) -->
  <g fill="none" stroke="{'#38e8ff' if xray else '#964758'}" stroke-linecap="round">
    <path d="M312,132 C228,108 148,144 64,126" stroke-width="11"/>
    <path d="M314,142 C222,136 142,162 48,158" stroke-width="10"/>
    <path d="M314,156 C228,168 152,192 68,184" stroke-width="11"/>
    <path d="M310,168 C236,192 168,220 96,220" stroke-width="9"/>
    <!-- Two extra-long feeding tentacles with hooked clubs -->
    <path d="M306,126 C210,78 122,94 26,64" stroke-width="5.5" stroke="{'#7ef9ff' if xray else '#d17586'}"/>
    <ellipse cx="26" cy="64" rx="18" ry="8" transform="rotate(14 26 64)" fill="{'#22d3ee' if xray else '#c96c7b'}"/>
    <path d="M306,174 C216,224 128,230 30,256" stroke-width="5.5" stroke="{'#7ef9ff' if xray else '#d17586'}"/>
    <ellipse cx="30" cy="256" rx="18" ry="8" transform="rotate(-14 30 256)" fill="{'#22d3ee' if xray else '#c96c7b'}"/>
  </g>
  <!-- Pointed muscular mantle + lateral arrow fins (drawn behind head for clean seam) -->
  <path d="M362,118 C472,96 604,108 724,150 C604,192 472,204 362,182 C348,162 348,138 362,118 Z" fill="url(#sqg)" stroke="{stroke}" stroke-width="2.2"/>
  <path d="M622,118 L704,64 C718,92 712,124 686,144 Z" fill="{col}" stroke="{stroke}" stroke-width="2"/>
  <path d="M622,182 L704,236 C718,208 712,176 686,156 Z" fill="{col}" stroke="{stroke}" stroke-width="2"/>
  {('<line x1="398" y1="150" x2="695" y2="150" stroke="#99f6e4" stroke-width="4" stroke-dasharray="14 6"/>' if xray else '')}
  <!-- Head & massive basketball-sized eye -->
  <ellipse cx="338" cy="150" rx="52" ry="44" fill="url(#sqg)" stroke="{stroke}" stroke-width="2"/>
  <circle cx="328" cy="144" r="22" fill="#071018" stroke="{'#7ef9ff' if xray else '#e0ac5c'}" stroke-width="2.5"/>
  <circle cx="324" cy="138" r="7" fill="{'#a8fbff' if xray else '#fff4b8'}"/>
</svg>"""
    return _svg_to_rgba(f"sq_body{'_x' if xray else ''}", svg, 760, 300)


# ---------------------------------------------------------------------------
# Public accessor
# ---------------------------------------------------------------------------

def get_creature_sprites(subject, xray=False):
    s = (subject or "sperm_whale").lower().strip()
    if s == "great_white_shark":
        return _shark_body(xray), _shark_tail(xray), True
    if s == "saltwater_crocodile":
        return _croc_body(xray), _croc_tail(xray), True
    if s == "orca":
        return _orca_body(xray), _whale_fluke(xray, "#0d1722", "#050b10", "#5ba4b8"), True
    if s == "giant_squid":
        return _squid_body(xray), None, False
    return _sperm_whale_body(xray), _whale_fluke(xray), True


def get_scuba_diver():
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 260 150">
  <defs>
    <linearGradient id="dv" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#1c303e"/><stop offset="100%" stop-color="#081219"/></linearGradient>
    <linearGradient id="tk" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#3c5a6c"/><stop offset="100%" stop-color="#1c2f3b"/></linearGradient>
  </defs>
  <rect x="96" y="28" width="76" height="24" rx="11" transform="rotate(-14 134 40)" fill="url(#tk)" stroke="#68a7ba" stroke-width="1.5" stroke-opacity="0.6"/>
  <rect x="166" y="22" width="12" height="14" rx="3" transform="rotate(-14 172 29)" fill="#62869a"/>
  <path d="M174,29 C198,26 218,38 214,62" fill="none" stroke="#426778" stroke-width="3" stroke-linecap="round"/>
  <path d="M98,84 L52,102 L14,124 L20,136 L62,114 L106,96 Z" fill="#0d1b24"/>
  <path d="M104,76 L58,82 L12,92 L12,106 L62,96 L112,90 Z" fill="url(#dv)"/>
  <path d="M98,74 C118,62 162,56 190,62 C202,65 204,78 192,84 C162,94 120,96 98,90 Z" fill="url(#dv)" stroke="#5ba4b8" stroke-width="1.5" stroke-opacity="0.5"/>
  <path d="M178,76 L196,104 L222,110" fill="none" stroke="#132530" stroke-width="11" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M184,74 L206,94 L232,96" fill="none" stroke="#1f3847" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>
  <circle cx="206" cy="56" r="19" fill="#0d1b24" stroke="#5ba4b8" stroke-width="1.4" stroke-opacity="0.55"/>
  <path d="M214,47 C225,47 228,58 223,64 L212,62 C210,56 211,50 214,47 Z" fill="#9ff7ff" fill-opacity="0.92"/>
  <circle cx="222" cy="69" r="5" fill="#4f7486"/>
</svg>"""
    return _svg_to_rgba("scuba_diver", svg, 260, 150)


def get_whaling_ship():
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 300">
  <defs>
    <linearGradient id="sail" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#c9d6dc" stop-opacity="0.88"/><stop offset="100%" stop-color="#5d7886" stop-opacity="0.72"/></linearGradient>
    <linearGradient id="hull" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#2c3944"/><stop offset="100%" stop-color="#0d151c"/></linearGradient>
  </defs>
  <line x1="330" y1="212" x2="404" y2="180" stroke="#1f2e3a" stroke-width="6" stroke-linecap="round"/>
  <line x1="128" y1="210" x2="128" y2="80" stroke="#1d2c36" stroke-width="6"/>
  <line x1="214" y1="212" x2="214" y2="34" stroke="#1d2c36" stroke-width="7"/>
  <line x1="296" y1="212" x2="296" y2="72" stroke="#1d2c36" stroke-width="6"/>
  <g stroke="#648394" stroke-width="1.2" stroke-opacity="0.45">
    <line x1="214" y1="42" x2="128" y2="90"/><line x1="214" y1="42" x2="296" y2="80"/>
    <line x1="296" y1="80" x2="394" y2="184"/><line x1="128" y1="90" x2="68" y2="208"/>
  </g>
  <path d="M96,112 C126,104 146,108 164,114 C168,140 162,162 156,176 C132,168 112,168 92,174 C98,150 98,132 96,112 Z" fill="url(#sail)"/>
  <path d="M170,66 C208,56 238,60 264,68 C272,96 266,118 258,130 C226,122 198,122 168,130 C174,104 174,84 170,66 Z" fill="url(#sail)"/>
  <path d="M166,136 C204,126 238,130 268,138 C276,162 270,180 262,192 C228,184 196,184 164,192 C170,168 170,152 166,136 Z" fill="url(#sail)"/>
  <path d="M262,98 C294,90 318,94 338,100 C344,124 338,144 332,158 C306,150 282,150 260,156 C266,132 266,114 262,98 Z" fill="url(#sail)"/>
  <path d="M312,90 L388,180 C360,178 338,176 318,180 Z" fill="url(#sail)" fill-opacity="0.82"/>
  <path d="M62,202 L348,200 L330,248 C290,262 130,264 78,244 Z" fill="url(#hull)" stroke="#4c6b7c" stroke-width="2"/>
  <line x1="78" y1="222" x2="338" y2="220" stroke="#e0ac5c" stroke-width="2.5" stroke-opacity="0.65"/>
  <circle cx="96" cy="212" r="4" fill="#fde047"/><circle cx="318" cy="212" r="3.5" fill="#fde047"/>
</svg>"""
    return _svg_to_rgba("whaling_ship", svg, 420, 300)
