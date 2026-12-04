"""Illustrated 2D Vector Props & Characters Library.

Provides rich, multi-layered, recognizable 2D physical objects and characters
(with subtle live micro-animations) so explainers show REAL objects instead of
text-only boxes:
  computer, cpu, ram_stick, ssd, motherboard,
  radio_set, broadcast_studio, radio_tower, car,
  person_talking, person_listening, smartphone_map, satellite_dish, speaker
"""
import math
import cairo
from .anim import clamp
from .draw import DRAW, setc, mix, rrect, fit, put_lines, glow_stroke, _begin

# Palette constants for rich illustrated props (work cleanly on dark/hud & light/studio)
SLATE_DARK = (0.10, 0.14, 0.21)
SLATE_MID = (0.20, 0.26, 0.36)
SLATE_LIGHT = (0.45, 0.54, 0.66)
METAL = (0.72, 0.78, 0.86)
PCB_GREEN = (0.09, 0.36, 0.24)
GOLD = (0.94, 0.76, 0.24)
COPPER = (0.88, 0.52, 0.24)
RED = (0.94, 0.28, 0.32)
SKIN = (0.94, 0.76, 0.62)
WOOD = (0.48, 0.30, 0.18)


def _prop_label(ctx, th, text, y, a, max_w=380):
    if not text:
        return
    lines, s, lh, _ = fit(th.font, text, max_w, 58, 28, 16, True)
    put_lines(ctx, th, lines, s, lh, True, th.fg, a, 0, y)


# ------------------------------------------------------------ computer ----
def _p_computer(ctx, th, t, a):
    # Monitor stand
    setc(ctx, SLATE_MID, a)
    ctx.rectangle(-0.14, 0.30, 0.28, 0.24); ctx.fill()
    rrect(ctx, -0.36, 0.52, 0.72, 0.10, 0.04); ctx.fill()
    # Monitor bezel
    rrect(ctx, -0.92, -0.58, 1.32, 0.90, 0.08)
    setc(ctx, SLATE_DARK, a); ctx.fill_preserve()
    setc(ctx, SLATE_LIGHT, a); ctx.set_line_width(0.03); ctx.stroke()
    # Glowing screen
    rrect(ctx, -0.84, -0.50, 1.16, 0.74, 0.04)
    setc(ctx, (0.04, 0.12, 0.20), a); ctx.fill()
    # Animated terminal lines on screen
    for i in range(4):
        w_ln = 0.38 + 0.14 * ((i * 7) % 4)
        setc(ctx, th.accent if i < 2 else th.good, a * 0.85)
        rrect(ctx, -0.76, -0.40 + i * 0.14, w_ln, 0.055, 0.02); ctx.fill()
    # Blinking cursor
    if math.sin(t * 6.0) > 0:
        setc(ctx, th.accent, a); ctx.rectangle(-0.76, 0.14, 0.08, 0.055); ctx.fill()
    # PC Tower on the right
    rrect(ctx, 0.48, -0.52, 0.48, 1.14, 0.06)
    setc(ctx, SLATE_DARK, a); ctx.fill_preserve()
    setc(ctx, th.accent, a * 0.7); ctx.set_line_width(0.025); ctx.stroke()
    # Tower vent slits
    setc(ctx, SLATE_MID, a)
    for k in range(4):
        rrect(ctx, 0.56, -0.36 + k * 0.10, 0.32, 0.045, 0.02); ctx.fill()
    # Pulsing power LED
    p_led = 0.55 + 0.45 * math.sin(t * 4.0)
    ctx.new_path(); ctx.arc(0.72, 0.34, 0.065, 0, 2 * math.pi)
    setc(ctx, th.good, a * p_led); ctx.fill()


# ----------------------------------------------------------------- cpu ----
def _p_cpu(ctx, th, t, a):
    # Gold contact pins around all 4 sides
    setc(ctx, GOLD, a)
    for i in range(-4, 5):
        p = i * 0.14
        ctx.rectangle(p - 0.03, -0.86, 0.06, 0.14)
        ctx.rectangle(p - 0.03, 0.72, 0.06, 0.14)
        ctx.rectangle(-0.86, p - 0.03, 0.14, 0.06)
        ctx.rectangle(0.72, p - 0.03, 0.14, 0.06)
    ctx.fill()
    # Green PCB substrate
    rrect(ctx, -0.72, -0.72, 1.44, 1.44, 0.10)
    setc(ctx, PCB_GREEN, a); ctx.fill_preserve()
    setc(ctx, GOLD, a * 0.6); ctx.set_line_width(0.025); ctx.stroke()
    # Corner orientation triangle
    ctx.move_to(-0.62, 0.62); ctx.line_to(-0.46, 0.62); ctx.line_to(-0.62, 0.46); ctx.close_path()
    setc(ctx, GOLD, a); ctx.fill()
    # Metallic IHS heat spreader
    rrect(ctx, -0.50, -0.50, 1.00, 1.00, 0.12)
    setc(ctx, METAL, a); ctx.fill_preserve()
    setc(ctx, SLATE_DARK, a); ctx.set_line_width(0.03); ctx.stroke()
    # Glowing animated silicon core window
    rrect(ctx, -0.26, -0.26, 0.52, 0.52, 0.06)
    pulse = 0.5 + 0.5 * math.sin(t * 4.5)
    setc(ctx, mix(SLATE_DARK, th.accent, 0.35 + 0.35 * pulse), a); ctx.fill_preserve()
    setc(ctx, th.accent, a); ctx.set_line_width(0.025); ctx.stroke()


# ----------------------------------------------------------- ram_stick ----
def _p_ram_stick(ctx, th, t, a):
    # PCB body
    rrect(ctx, -0.96, -0.34, 1.92, 0.60, 0.06)
    setc(ctx, PCB_GREEN, a); ctx.fill_preserve()
    setc(ctx, th.accent, a * 0.6); ctx.set_line_width(0.025); ctx.stroke()
    # Top heatspreader bar
    rrect(ctx, -0.96, -0.36, 1.92, 0.12, 0.04)
    setc(ctx, SLATE_DARK, a); ctx.fill()
    # 6 DRAM chips with animated activity highlight
    active_idx = int(t * 3.0) % 6
    for i in range(6):
        x = -0.82 + i * 0.28
        rrect(ctx, x, -0.14, 0.20, 0.28, 0.03)
        setc(ctx, mix(SLATE_DARK, th.accent, 0.55 if i == active_idx else 0.0), a)
        ctx.fill_preserve()
        setc(ctx, SLATE_LIGHT, a * 0.5); ctx.set_line_width(0.015); ctx.stroke()
    # Gold edge connector teeth + notch
    setc(ctx, GOLD, a)
    for i in range(16):
        if i == 8:
            continue
        ctx.rectangle(-0.88 + i * 0.11, 0.26, 0.07, 0.14)
    ctx.fill()


# ----------------------------------------------------------------- ssd ----
def _p_ssd(ctx, th, t, a):
    rrect(ctx, -0.92, -0.38, 1.84, 0.76, 0.08)
    setc(ctx, SLATE_DARK, a); ctx.fill_preserve()
    setc(ctx, th.accent2, a * 0.8); ctx.set_line_width(0.03); ctx.stroke()
    # Controller + 2 NAND flash chips
    rrect(ctx, -0.68, -0.22, 0.34, 0.44, 0.04)
    setc(ctx, METAL, a); ctx.fill()
    for x in (-0.22, 0.26):
        rrect(ctx, x, -0.24, 0.38, 0.48, 0.04)
        setc(ctx, SLATE_MID, a); ctx.fill_preserve()
        setc(ctx, SLATE_LIGHT, a * 0.5); ctx.set_line_width(0.02); ctx.stroke()
    # Gold M.2 connector pins on left
    setc(ctx, GOLD, a)
    for k in range(5):
        ctx.rectangle(-0.98, -0.26 + k * 0.12, 0.10, 0.07)
    ctx.fill()
    # Blinking NVMe activity LED
    led = 0.35 + 0.65 * abs(math.sin(t * 7.0))
    ctx.new_path(); ctx.arc(0.76, -0.22, 0.055, 0, 2 * math.pi)
    setc(ctx, th.good, a * led); ctx.fill()


# --------------------------------------------------------- motherboard ----
def _p_motherboard(ctx, th, t, a):
    rrect(ctx, -0.92, -0.74, 1.84, 1.48, 0.08)
    setc(ctx, (0.07, 0.20, 0.18), a); ctx.fill_preserve()
    setc(ctx, th.accent, a * 0.7); ctx.set_line_width(0.03); ctx.stroke()
    # Glowing copper traces
    setc(ctx, th.accent, a * 0.35); ctx.set_line_width(0.02)
    ctx.move_to(-0.20, -0.15); ctx.line_to(0.28, -0.15); ctx.line_to(0.28, 0.35); ctx.stroke()
    ctx.move_to(-0.20, 0.05); ctx.line_to(-0.62, 0.05); ctx.line_to(-0.62, 0.45); ctx.stroke()
    # CPU socket
    rrect(ctx, -0.42, -0.42, 0.52, 0.52, 0.05)
    setc(ctx, SLATE_MID, a); ctx.fill_preserve()
    setc(ctx, GOLD, a * 0.8); ctx.set_line_width(0.02); ctx.stroke()
    # 2 RAM slots
    for x in (0.34, 0.52):
        rrect(ctx, x, -0.56, 0.10, 0.88, 0.02)
        setc(ctx, SLATE_DARK, a); ctx.fill_preserve()
        setc(ctx, th.accent2, a * 0.7); ctx.set_line_width(0.015); ctx.stroke()
    # PCIe slot + CMOS coin battery
    rrect(ctx, -0.68, 0.36, 0.88, 0.12, 0.03)
    setc(ctx, SLATE_LIGHT, a); ctx.fill()
    ctx.new_path(); ctx.arc(0.62, 0.48, 0.12, 0, 2 * math.pi)
    setc(ctx, METAL, a); ctx.fill()


# ----------------------------------------------------------- radio_set ----
def _p_radio_set(ctx, th, t, a):
    # Telescoping antenna extending from top-left
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(-0.66, -0.44); ctx.line_to(-0.22, -0.96)
    setc(ctx, METAL, a); ctx.set_line_width(0.045); ctx.stroke()
    ctx.new_path(); ctx.arc(-0.22, -0.96, 0.055, 0, 2 * math.pi)
    setc(ctx, th.accent, a); ctx.fill()
    # Carry handle
    ctx.new_path(); ctx.move_to(-0.56, -0.44); ctx.line_to(-0.56, -0.62)
    ctx.line_to(0.56, -0.62); ctx.line_to(0.56, -0.44)
    setc(ctx, SLATE_LIGHT, a); ctx.set_line_width(0.05); ctx.stroke()
    # Main radio body
    rrect(ctx, -0.92, -0.46, 1.84, 1.12, 0.14)
    setc(ctx, mix(WOOD, SLATE_DARK, 0.45), a); ctx.fill_preserve()
    setc(ctx, METAL, a * 0.8); ctx.set_line_width(0.035); ctx.stroke()
    # Left speaker grille (perforated horizontal ribs)
    rrect(ctx, -0.80, -0.32, 0.82, 0.84, 0.08)
    setc(ctx, SLATE_DARK, a); ctx.fill()
    vib = 0.015 * math.sin(t * 18.0)
    setc(ctx, SLATE_LIGHT, a * 0.65); ctx.set_line_width(0.025)
    for k in range(6):
        yy = -0.22 + k * 0.13
        ctx.move_to(-0.72, yy); ctx.line_to(-0.06, yy)
    ctx.stroke()
    # Subtle speaker pulse ring
    ctx.new_path(); ctx.arc(-0.39, 0.10, 0.24 + vib, 0, 2 * math.pi)
    setc(ctx, th.accent, a * 0.25); ctx.set_line_width(0.025); ctx.stroke()
    # Right glowing frequency tuning dial
    rrect(ctx, 0.12, -0.32, 0.68, 0.36, 0.06)
    setc(ctx, (0.04, 0.16, 0.24), a); ctx.fill_preserve()
    setc(ctx, th.accent, a * 0.9); ctx.set_line_width(0.025); ctx.stroke()
    # Scale ticks
    setc(ctx, th.fg, a * 0.65); ctx.set_line_width(0.015)
    for k in range(8):
        xx = 0.18 + k * 0.08
        ctx.move_to(xx, -0.24); ctx.line_to(xx, -0.10 if k % 2 == 0 else -0.16)
    ctx.stroke()
    # Animated red tuning needle sweeping gently
    nx = 0.46 + 0.16 * math.sin(t * 1.4)
    ctx.move_to(nx, -0.30); ctx.line_to(nx, 0.02)
    setc(ctx, RED, a); ctx.set_line_width(0.03); ctx.stroke()
    # Two rotary knobs (Volume + Tune)
    for kx in (0.28, 0.64):
        ctx.new_path(); ctx.arc(kx, 0.32, 0.14, 0, 2 * math.pi)
        setc(ctx, SLATE_MID, a); ctx.fill_preserve()
        setc(ctx, METAL, a); ctx.set_line_width(0.025); ctx.stroke()
        ctx.move_to(kx, 0.32); ctx.line_to(kx + 0.08, 0.24)
        setc(ctx, th.accent, a); ctx.set_line_width(0.025); ctx.stroke()


# ---------------------------------------------------- broadcast_studio ----
def _p_broadcast_studio(ctx, th, t, a):
    # Studio backdrop frame
    rrect(ctx, -0.96, -0.78, 1.92, 1.48, 0.12)
    setc(ctx, SLATE_DARK, a * 0.92); ctx.fill_preserve()
    setc(ctx, th.accent, a * 0.6); ctx.set_line_width(0.028); ctx.stroke()
    # Glowing blinking "ON AIR" sign top-right
    on_a = 0.65 + 0.35 * math.sin(t * 5.0)
    rrect(ctx, 0.22, -0.66, 0.62, 0.24, 0.05)
    setc(ctx, RED, a * on_a); ctx.fill()
    ctx.select_font_face(th.font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(0.125)
    ext = ctx.text_extents("ON AIR")
    setc(ctx, (1, 1, 1), a)
    ctx.move_to(0.53 - ext.width / 2.0 - ext.x_bearing, -0.54 - ext.height / 2.0 - ext.y_bearing)
    ctx.show_text("ON AIR")
    # Studio host character (left side)
    ctx.new_path(); ctx.arc(-0.46, -0.22, 0.19, 0, 2 * math.pi)
    setc(ctx, SKIN, a); ctx.fill()
    # Headphones band + earcup
    ctx.new_path(); ctx.arc(-0.46, -0.24, 0.22, math.pi * 1.05, math.pi * 1.95)
    setc(ctx, th.accent, a); ctx.set_line_width(0.045); ctx.stroke()
    rrect(ctx, -0.68, -0.28, 0.08, 0.14, 0.03); setc(ctx, SLATE_LIGHT, a); ctx.fill()
    # Host torso
    ctx.new_path(); ctx.arc(-0.46, 0.42, 0.36, math.pi, 2 * math.pi); ctx.close_path()
    setc(ctx, th.accent2, a); ctx.fill()
    # Animated voice waves from host mouth to mic
    for k in range(3):
        ph = ((t * 2.2 + k * 0.33) % 1.0)
        r = 0.08 + ph * 0.24
        ctx.new_path(); ctx.arc(-0.22, -0.18, r, -0.6, 0.6)
        setc(ctx, th.accent, a * (1.0 - ph) * 0.9); ctx.set_line_width(0.025); ctx.stroke()
    # Studio condenser microphone on boom arm
    ctx.move_to(0.56, 0.38); ctx.line_to(0.32, -0.06); ctx.line_to(0.08, -0.12)
    setc(ctx, METAL, a); ctx.set_line_width(0.035); ctx.stroke()
    rrect(ctx, -0.02, -0.22, 0.16, 0.24, 0.07)
    setc(ctx, SLATE_LIGHT, a); ctx.fill_preserve()
    setc(ctx, th.accent, a); ctx.set_line_width(0.02); ctx.stroke()
    # Studio console desk
    rrect(ctx, -0.88, 0.36, 1.76, 0.26, 0.05)
    setc(ctx, SLATE_MID, a); ctx.fill()
    # Mixing faders
    for i in range(4):
        fx = 0.14 + i * 0.16
        ctx.move_to(fx, 0.42); ctx.line_to(fx, 0.56)
        setc(ctx, th.good if i % 2 == 0 else th.warn, a); ctx.set_line_width(0.03); ctx.stroke()


# --------------------------------------------------------- radio_tower ----
def _p_radio_tower(ctx, th, t, a):
    # Steel truss legs
    setc(ctx, METAL, a); ctx.set_line_width(0.045); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(0, -0.78); ctx.line_to(-0.52, 0.86)
    ctx.move_to(0, -0.78); ctx.line_to(0.52, 0.86); ctx.stroke()
    # Cross-bracing lattice
    setc(ctx, SLATE_LIGHT, a * 0.85); ctx.set_line_width(0.028)
    levels = [(-0.42, 0.12), (-0.08, 0.23), (0.28, 0.34), (0.64, 0.46)]
    for y, w in levels:
        ctx.move_to(-w, y); ctx.line_to(w, y)
    for i in range(len(levels) - 1):
        y1, w1 = levels[i]; y2, w2 = levels[i + 1]
        ctx.move_to(-w1, y1); ctx.line_to(w2, y2)
        ctx.move_to(w1, y1); ctx.line_to(-w2, y2)
    ctx.stroke()
    # Blinking red beacon at tip
    blink = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * 5.0))
    ctx.new_path(); ctx.arc(0, -0.82, 0.16, 0, 2 * math.pi)
    setc(ctx, RED, a * 0.25 * blink); ctx.fill()
    ctx.new_path(); ctx.arc(0, -0.82, 0.08, 0, 2 * math.pi)
    setc(ctx, RED, a * blink); ctx.fill()
    # Expanding radio arcs from tip
    for k in range(2):
        ph = (t * 1.2 + k * 0.5) % 1.0
        r = 0.22 + ph * 0.55
        setc(ctx, th.accent, a * (1.0 - ph) * 0.85); ctx.set_line_width(0.03)
        ctx.new_path(); ctx.arc(0, -0.82, r, -0.65, 0.65); ctx.stroke()
        ctx.new_path(); ctx.arc(0, -0.82, r, math.pi - 0.65, math.pi + 0.65); ctx.stroke()


# ----------------------------------------------------------------- car ----
def _p_car(ctx, th, t, a):
    # Road line underneath
    setc(ctx, SLATE_LIGHT, a * 0.4); ctx.set_line_width(0.03)
    ctx.move_to(-0.98, 0.54); ctx.line_to(0.98, 0.54); ctx.stroke()
    # Roof radio antenna
    ctx.move_to(-0.28, -0.34); ctx.line_to(-0.48, -0.74)
    setc(ctx, METAL, a); ctx.set_line_width(0.03); ctx.stroke()
    ctx.new_path(); ctx.arc(-0.48, -0.74, 0.045, 0, 2 * math.pi)
    setc(ctx, th.accent, a); ctx.fill()
    # Car body
    ctx.new_path()
    ctx.move_to(-0.88, 0.28)
    ctx.line_to(-0.86, -0.02)
    ctx.line_to(-0.50, -0.08)
    ctx.line_to(-0.24, -0.36)
    ctx.line_to(0.32, -0.36)
    ctx.line_to(0.58, -0.06)
    ctx.line_to(0.88, 0.02)
    ctx.line_to(0.90, 0.28)
    ctx.close_path()
    setc(ctx, th.accent, a * 0.92); ctx.fill_preserve()
    setc(ctx, th.fg, a * 0.6); ctx.set_line_width(0.025); ctx.stroke()
    # Cabin window + driver silhouette inside
    ctx.new_path()
    ctx.move_to(-0.40, -0.08); ctx.line_to(-0.20, -0.30); ctx.line_to(0.28, -0.30); ctx.line_to(0.48, -0.08); ctx.close_path()
    setc(ctx, SLATE_DARK, a * 0.9); ctx.fill()
    # Driver head silhouette
    ctx.new_path(); ctx.arc(0.08, -0.18, 0.08, 0, 2 * math.pi)
    setc(ctx, SKIN, a); ctx.fill()
    # Headlight beam
    ctx.new_path(); ctx.arc(0.84, 0.08, 0.06, 0, 2 * math.pi)
    setc(ctx, (1.0, 0.95, 0.55), a); ctx.fill()
    # Spinning wheels
    ang = t * 6.0
    for wx in (-0.52, 0.52):
        ctx.new_path(); ctx.arc(wx, 0.32, 0.20, 0, 2 * math.pi)
        setc(ctx, SLATE_DARK, a); ctx.fill_preserve()
        setc(ctx, METAL, a); ctx.set_line_width(0.04); ctx.stroke()
        # Spokes
        setc(ctx, SLATE_LIGHT, a); ctx.set_line_width(0.025)
        for s in range(3):
            sa = ang + s * math.pi / 3
            ctx.move_to(wx - 0.12 * math.cos(sa), 0.32 - 0.12 * math.sin(sa))
            ctx.line_to(wx + 0.12 * math.cos(sa), 0.32 + 0.12 * math.sin(sa))
        ctx.stroke()


# ------------------------------------------------------ person_talking ----
def _p_person_talking(ctx, th, t, a):
    bob = 0.02 * math.sin(t * 2.8)
    blink = 0.15 if (t % 3.6) > 3.45 else 1.0
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    # Jointed legs
    setc(ctx, SLATE_DARK, a); ctx.set_line_width(0.09)
    ctx.move_to(-0.28, 0.34); ctx.line_to(-0.30, 0.80)
    ctx.move_to(-0.08, 0.34); ctx.line_to(-0.06, 0.80); ctx.stroke()
    # Rounded torso
    rrect(ctx, -0.42, -0.18 + bob, 0.48, 0.58, 0.14)
    setc(ctx, th.accent2, a); ctx.fill_preserve()
    setc(ctx, SLATE_DARK, a * 0.5); ctx.set_line_width(0.025); ctx.stroke()
    # Jointed arm holding mic
    setc(ctx, SLATE_DARK, a); ctx.set_line_width(0.075)
    ctx.move_to(0.04, -0.02 + bob); ctx.line_to(0.24, 0.12 + bob); ctx.line_to(0.30, -0.10 + bob); ctx.stroke()
    # Head + eyes + talking mouth
    ctx.new_path(); ctx.arc(-0.18, -0.44 + bob, 0.22, 0, 2 * math.pi)
    setc(ctx, SKIN, a); ctx.fill_preserve()
    setc(ctx, SLATE_DARK, a * 0.5); ctx.set_line_width(0.025); ctx.stroke()
    setc(ctx, SLATE_DARK, a)
    for ex in (-0.24, -0.10):
        ctx.save(); ctx.translate(ex, -0.47 + bob); ctx.scale(1.0, blink)
        ctx.new_path(); ctx.arc(0, 0, 0.028, 0, 2 * math.pi); ctx.fill(); ctx.restore()
    mo = 0.025 + 0.025 * abs(math.sin(t * 9.0))
    ctx.new_path()
    ctx.save(); ctx.translate(-0.14, -0.35 + bob); ctx.scale(0.05, mo); ctx.arc(0, 0, 1, 0, 2 * math.pi); ctx.restore(); ctx.fill()
    # Mic
    ctx.move_to(0.30, -0.10 + bob); ctx.line_to(0.36, -0.28 + bob)
    setc(ctx, METAL, a); ctx.set_line_width(0.045); ctx.stroke()
    ctx.new_path(); ctx.arc(0.38, -0.32 + bob, 0.08, 0, 2 * math.pi)
    setc(ctx, SLATE_MID, a); ctx.fill()
    # Speaking arcs
    for k in range(3):
        ph = (t * 2.0 + k * 0.33) % 1.0
        r = 0.14 + ph * 0.34
        ctx.new_path(); ctx.arc(0.14, -0.38 + bob, r, -0.55, 0.55)
        setc(ctx, th.accent, a * (1.0 - ph)); ctx.set_line_width(0.032); ctx.stroke()


# ---------------------------------------------------- person_listening ----
def _p_person_listening(ctx, th, t, a):
    # Head
    ctx.new_path(); ctx.arc(0.10, -0.38, 0.24, 0, 2 * math.pi)
    setc(ctx, SKIN, a); ctx.fill()
    # Headphones
    ctx.new_path(); ctx.arc(0.10, -0.40, 0.28, math.pi * 1.05, math.pi * 1.95)
    setc(ctx, th.good, a); ctx.set_line_width(0.055); ctx.stroke()
    rrect(ctx, -0.20, -0.46, 0.09, 0.18, 0.04); setc(ctx, th.good, a); ctx.fill()
    rrect(ctx, 0.31, -0.46, 0.09, 0.18, 0.04); setc(ctx, th.good, a); ctx.fill()
    # Shoulders/body
    ctx.new_path(); ctx.arc(0.10, 0.62, 0.52, math.pi, 2 * math.pi); ctx.close_path()
    setc(ctx, th.accent, a); ctx.fill()
    # Incoming music/audio ripples from left
    for k in range(2):
        ph = (t * 1.8 + k * 0.5) % 1.0
        r = 0.16 + ph * 0.32
        ctx.new_path(); ctx.arc(-0.32, -0.38, r, -0.6, 0.6)
        setc(ctx, th.good, a * (1.0 - ph)); ctx.set_line_width(0.032); ctx.stroke()


# ------------------------------------------------------ smartphone_map ----
def _p_smartphone_map(ctx, th, t, a):
    # Phone chassis
    rrect(ctx, -0.52, -0.88, 1.04, 1.76, 0.14)
    setc(ctx, SLATE_DARK, a); ctx.fill_preserve()
    setc(ctx, METAL, a * 0.85); ctx.set_line_width(0.035); ctx.stroke()
    # Screen area
    rrect(ctx, -0.44, -0.74, 0.88, 1.48, 0.08)
    setc(ctx, (0.07, 0.15, 0.24), a); ctx.fill()
    # Street map grid lines
    setc(ctx, SLATE_LIGHT, a * 0.35); ctx.set_line_width(0.025)
    for y in (-0.42, -0.08, 0.26, 0.52):
        ctx.move_to(-0.42, y); ctx.line_to(0.42, y)
    for x in (-0.22, 0.14):
        ctx.move_to(x, -0.72); ctx.line_to(x, 0.72)
    ctx.stroke()
    # Highlighted GPS navigation route
    setc(ctx, th.accent, a); ctx.set_line_width(0.05); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(-0.22, 0.52); ctx.line_to(-0.22, -0.08); ctx.line_to(0.14, -0.08); ctx.line_to(0.14, -0.48); ctx.stroke()
    # Pulsing blue GPS location dot
    p = (t * 1.4) % 1.0
    ctx.new_path(); ctx.arc(-0.22, 0.22, 0.08 + p * 0.18, 0, 2 * math.pi)
    setc(ctx, th.accent, a * (1.0 - p) * 0.6); ctx.fill()
    ctx.new_path(); ctx.arc(-0.22, 0.22, 0.085, 0, 2 * math.pi)
    setc(ctx, th.accent, a); ctx.fill_preserve()
    setc(ctx, (1, 1, 1), a); ctx.set_line_width(0.025); ctx.stroke()


# ------------------------------------------------------ satellite_dish ----
def _p_satellite_dish(ctx, th, t, a):
    # Pedestal
    setc(ctx, SLATE_MID, a)
    ctx.move_to(-0.36, 0.78); ctx.line_to(-0.14, 0.24); ctx.line_to(0.14, 0.24); ctx.line_to(0.36, 0.78); ctx.close_path(); ctx.fill()
    # Parabolic dish tilted 35 deg
    ctx.save(); ctx.translate(0, 0.04); ctx.rotate(-0.62)
    ctx.new_path(); ctx.arc(0, -0.10, 0.68, 0.15 * math.pi, 0.85 * math.pi)
    setc(ctx, METAL, a); ctx.set_line_width(0.08); ctx.stroke()
    # Feed horn
    ctx.move_to(0, 0.58); ctx.line_to(0, -0.06)
    setc(ctx, SLATE_LIGHT, a); ctx.set_line_width(0.035); ctx.stroke()
    ctx.new_path(); ctx.arc(0, -0.10, 0.075, 0, 2 * math.pi)
    setc(ctx, th.accent, a); ctx.fill()
    ctx.restore()


# ------------------------------------------------------------- speaker ----
def _p_speaker(ctx, th, t, a):
    rrect(ctx, -0.58, -0.82, 1.16, 1.64, 0.12)
    setc(ctx, SLATE_DARK, a); ctx.fill_preserve()
    setc(ctx, METAL, a * 0.8); ctx.set_line_width(0.035); ctx.stroke()
    # Tweeter (top)
    ctx.new_path(); ctx.arc(0, -0.42, 0.20, 0, 2 * math.pi)
    setc(ctx, SLATE_MID, a); ctx.fill_preserve()
    setc(ctx, th.accent, a); ctx.set_line_width(0.025); ctx.stroke()
    # Vibrating Woofer (bottom)
    vib = 0.025 * math.sin(t * 20.0)
    ctx.new_path(); ctx.arc(0, 0.24, 0.38 + vib, 0, 2 * math.pi)
    setc(ctx, SLATE_MID, a); ctx.fill_preserve()
    setc(ctx, th.good, a); ctx.set_line_width(0.035); ctx.stroke()
    ctx.new_path(); ctx.arc(0, 0.24, 0.14 + vib * 0.6, 0, 2 * math.pi)
    setc(ctx, SLATE_DARK, a); ctx.fill()


PROPS = {
    "computer": _p_computer,
    "cpu": _p_cpu,
    "ram_stick": _p_ram_stick,
    "ssd": _p_ssd,
    "motherboard": _p_motherboard,
    "radio_set": _p_radio_set,
    "broadcast_studio": _p_broadcast_studio,
    "radio_tower": _p_radio_tower,
    "car": _p_car,
    "person_talking": _p_person_talking,
    "person_listening": _p_person_listening,
    "smartphone_map": _p_smartphone_map,
    "satellite_dish": _p_satellite_dish,
    "speaker": _p_speaker,
}
PROP_NAMES = tuple(sorted(PROPS))


def draw_prop(ctx, th, o, v):
    from .prop_engine import load_json_prop, draw_json_prop
    d = o.data
    pname = d.get("prop")
    spec = {"shapes": d["shapes"]} if d.get("shapes") else (load_json_prop(pname) if pname else None)
    fn = PROPS.get(pname) if spec is None else None
    if spec is None and fn is None:
        return
    _begin(ctx, o, v, 0.05)
    a = v.alpha
    R = min(o.w, o.h) / 2.0
    # Subtle soft studio ground shadow
    ctx.save(); ctx.translate(0, R * 0.88); ctx.scale(1.0, 0.16)
    ctx.new_path(); ctx.arc(0, 0, R * 0.72, 0, 2 * math.pi)
    setc(ctx, (0.05, 0.08, 0.14), 0.11 * a); ctx.fill(); ctx.restore()
    if v.glow > 0.01:
        # Clean concentric accent ring + subtle scale elevation (no raw filled circle)
        ctx.scale(1.0 + 0.045 * v.glow, 1.0 + 0.045 * v.glow)
        ctx.new_path(); ctx.arc(0, 0, R * 1.08, 0, 2 * math.pi)
        setc(ctx, th.accent, 0.28 * v.glow * a); ctx.set_line_width(3.5); ctx.stroke()
    ctx.save()
    if o.data.get("_rot_deg"):
        ctx.rotate(math.radians(o.data["_rot_deg"]))
    ctx.scale(R, R)
    if spec is not None:
        draw_json_prop(ctx, th, spec, v.t, a, prog=clamp(v.progress), xray=float(o.data.get('_xray', 0.0)))
    else:
        fn(ctx, th, v.t, a)
    ctx.restore()
    _prop_label(ctx, th, d.get("label", ""), R + 28, a)
    ctx.restore()


DRAW["prop"] = draw_prop
