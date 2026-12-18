"""
SENTINEL AI — Deterministic 1280x720 Display Frame Sequence Generator (300 frames @ 24fps = 12.5s).
Produces Titanium Intelligence (#101114 / #202228 / #818CF8 / #B8BEC9) screen textures mapped onto
the Blender CNC laptop screen AND seamlessly continued into the digital investigation + Hindsight recall!
"""

from __future__ import annotations

import argparse
import math
import os
from typing import Tuple

from PIL import Image, ImageDraw, ImageFont

W, H = 1280, 720

# Titanium Intelligence Palette
BG_MAIN = (16, 17, 20)
BG_SEC = (22, 23, 27)
BG_SURF = (32, 34, 40)
BG_ELEV = (41, 44, 51)
BORDER = (48, 51, 58)
TITANIUM = (184, 190, 201)
INDIGO = (129, 140, 248)
INDIGO_BTN = (79, 70, 229)
TEXT_PRI = (244, 245, 247)
TEXT_SEC = (161, 167, 179)
TEXT_MUT = (133, 139, 151)

# Strictly Scoped Semantic Status Colors
SEM_CRIT = (255, 89, 100)
SEM_WARN = (245, 158, 11)
SEM_OK = (34, 197, 94)


def _load_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


FONT_DIR = r"C:\Windows\Fonts"
F_H1 = _load_font([os.path.join(FONT_DIR, "segoeuib.ttf"), os.path.join(FONT_DIR, "arialbd.ttf")], 44)
F_H2 = _load_font([os.path.join(FONT_DIR, "segoeuib.ttf"), os.path.join(FONT_DIR, "arialbd.ttf")], 28)
F_H3 = _load_font([os.path.join(FONT_DIR, "segoeuisb.ttf"), os.path.join(FONT_DIR, "segoeuib.ttf"), os.path.join(FONT_DIR, "arialbd.ttf")], 21)
F_BODY = _load_font([os.path.join(FONT_DIR, "segoeui.ttf"), os.path.join(FONT_DIR, "arial.ttf")], 18)
F_MONO = _load_font([os.path.join(FONT_DIR, "consola.ttf"), os.path.join(FONT_DIR, "cour.ttf")], 16)
F_MONO_B = _load_font([os.path.join(FONT_DIR, "consolab.ttf"), os.path.join(FONT_DIR, "consola.ttf")], 17)


def clamp01(v: float) -> float:
    return max(0.0, min(1.0, v))


def ease_out_cubic(t: float) -> float:
    t = clamp01(t)
    return 1.0 - (1.0 - t) ** 3


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * clamp01(t)


def lerp_rgb(c1: Tuple[int, int, int], c2: Tuple[int, int, int], t: float) -> Tuple[int, int, int]:
    t = clamp01(t)
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def rounded_panel(draw: ImageDraw.ImageDraw, xy: Tuple[int, int, int, int], fill, outline=BORDER, r: int = 12, width: int = 2) -> None:
    draw.rounded_rectangle(xy, radius=r, fill=fill, outline=outline, width=width)


def draw_bezier_arc(
    draw: ImageDraw.ImageDraw,
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    p2: Tuple[float, float],
    color: Tuple[int, int, int],
    progress: float,
    width: int = 4,
) -> None:
    steps = 48
    max_i = max(1, int(steps * clamp01(progress)))
    pts = []
    for i in range(max_i + 1):
        t = i / steps
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t ** 2 * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t ** 2 * p2[1]
        pts.append((x, y))
    if len(pts) >= 2:
        draw.line(pts, fill=color, width=width)
        tip = pts[-1]
        draw.ellipse((tip[0] - 6, tip[1] - 6, tip[0] + 6, tip[1] + 6), fill=color)


def draw_brand_s(draw: ImageDraw.ImageDraw, cx: float, cy: float, scale: float = 1.0, accent=INDIGO) -> None:
    s = scale
    pts = [
        (cx + 26 * s, cy - 30 * s),
        (cx - 18 * s, cy - 30 * s),
        (cx - 28 * s, cy - 16 * s),
        (cx - 18 * s, cy - 2 * s),
        (cx + 18 * s, cy + 4 * s),
        (cx + 28 * s, cy + 18 * s),
        (cx + 18 * s, cy + 32 * s),
        (cx - 26 * s, cy + 32 * s),
    ]
    draw.line(pts, fill=TITANIUM, width=max(3, int(9 * s)), joint="curve")
    draw.line(pts, fill=accent, width=max(1, int(3 * s)), joint="curve")


def render_workstation_or_incident(frame: int) -> Image.Image:
    """Frames 1..134: Normal workstation -> SSO popup + click -> Fictional unauthorized session alert."""
    img = Image.new("RGB", (W, H), BG_MAIN)
    draw = ImageDraw.Draw(img)

    # Top bar
    draw.rectangle((0, 0, W, 62), fill=BG_SEC)
    draw.line((0, 62, W, 62), fill=BORDER, width=2)
    draw.text((34, 19), "SENTINEL WORKSTATION  /  AUTH-EDGE TELEMETRY", font=F_MONO_B, fill=TITANIUM)

    is_incident = frame >= 74
    status_col = SEM_CRIT if is_incident else SEM_OK
    status_txt = "ALERT: SESSION ANOMALY" if is_incident else "STATUS: NOMINAL"
    rounded_panel(draw, (W - 310, 14, W - 32, 48), BG_SURF, outline=status_col, r=8, width=2)
    draw.ellipse((W - 294, 26, W - 282, 38), fill=status_col)
    draw.text((W - 270, 22), status_txt, font=F_MONO_B, fill=TEXT_PRI)

    # Left metric cards
    cards = [
        ("auth-edge-eu", "14 ms" if not is_incident else "182 ms", "Gateway health"),
        ("Active Sessions", "1,284" if not is_incident else "1,285 (+1 flagged)", "SSO cluster"),
        ("Policy Engine", "Strict OAuth2" if not is_incident else "Replay Detected", "Verification"),
    ]
    for i, (title, val, sub) in enumerate(cards):
        x0 = 36 + i * 412
        rounded_panel(draw, (x0, 90, x0 + 388, 222), BG_SURF, outline=SEM_CRIT if (is_incident and i == 1) else BORDER, r=12)
        draw.text((x0 + 22, 108), title, font=F_BODY, fill=TEXT_SEC)
        draw.text((x0 + 22, 140), val, font=F_H2, fill=SEM_CRIT if (is_incident and i == 1) else TEXT_PRI)
        draw.text((x0 + 22, 184), sub, font=F_MONO, fill=TEXT_MUT)

    # Central telemetry panel + live waveform
    rounded_panel(draw, (36, 248, W - 36, 678), BG_SURF, outline=SEM_CRIT if is_incident else BORDER, r=12)
    draw.text((64, 272), "Live Edge Request & Session Stream (Simulated)", font=F_H3, fill=TEXT_PRI)
    draw.line((64, 310, W - 64, 310), fill=BORDER, width=1)

    wave_pts = []
    for k in range(60):
        px = 68 + k * 19.3
        phase = (k + frame * 0.65) * 0.28
        amp = 22.0 + (78.0 if (is_incident and k > 34) else 0.0)
        py = 445 - math.sin(phase) * (16.0 if not is_incident else 24.0) - (amp if (is_incident and k in (38, 42, 46, 50)) else 0.0)
        wave_pts.append((px, py))
    draw.line(wave_pts, fill=SEM_CRIT if is_incident else INDIGO, width=4)

    # Suspicious SSO Notification Toast (Frames 44..75) — upper-right so operator shoulder never obscures button
    if 44 <= frame <= 75:
        slide = ease_out_cubic((frame - 44) / 12.0)
        tx = int(lerp(W + 20, W - 510, slide))
        rounded_panel(draw, (tx, 270, tx + 460, 456), BG_ELEV, outline=SEM_WARN, r=12, width=2)
        draw.rectangle((tx + 2, 272, tx + 8, 454), fill=SEM_WARN)
        draw.text((tx + 24, 288), "SECURITY PROMPT  ·  ACTION REQUIRED", font=F_MONO_B, fill=SEM_WARN)
        draw.text((tx + 24, 320), "Verify Admin SSO Session", font=F_H3, fill=TEXT_PRI)
        draw.text((tx + 24, 352), "Origin: edge-login-proxy (unrecognized)", font=F_BODY, fill=TEXT_SEC)
        btn_pressed = frame >= 70
        btn_fill = (60, 52, 190) if btn_pressed else INDIGO_BTN
        rounded_panel(draw, (tx + 24, 392, tx + 224, 434), btn_fill, outline=INDIGO, r=8, width=1)
        draw.text((tx + 54, 402), "Verify Session", font=F_BODY, fill=TEXT_PRI)

        # Simulated pointer gliding onto button & clicking at f72
        if frame >= 50:
            p = ease_out_cubic((frame - 50) / 18.0)
            cx = lerp(580, tx + 130, p)
            cy = lerp(340, 414, p)
            if frame >= 71:
                draw.ellipse((cx - 18, cy - 18, cx + 18, cy + 18), outline=INDIGO, width=3)
            draw.polygon([(cx, cy), (cx + 18, cy + 12), (cx + 7, cy + 15), (cx + 4, cy + 25)], fill=TEXT_PRI, outline=BG_MAIN)

    # Incident Detected Overlay Card (Frames 74..134)
    if frame >= 74:
        # Clean restrained 3-frame scan pulse right on detection
        if frame <= 77:
            draw.rectangle((36, 250 + (frame - 74) * 120, W - 36, 258 + (frame - 74) * 120), fill=SEM_CRIT)
        fade = ease_out_cubic((frame - 74) / 10.0)
        card_top = int(lerp(560, 495, fade))
        rounded_panel(draw, (64, card_top, W - 64, 654), BG_ELEV, outline=SEM_CRIT, r=12, width=2)
        draw.text((92, card_top + 18), "INCIDENT DETECTED  ·  inc-sim-2041  ·  auth-edge  ·  CRITICAL", font=F_MONO_B, fill=SEM_CRIT)
        draw.text((92, card_top + 48), "Simulated Unauthorized Admin Session — Token Replay (198.51.100.77)", font=F_H2, fill=TEXT_PRI)

        rows = [
            (80, "14:02:11 UTC · User clicked spoofed SSO verification notice"),
            (92, "14:02:14 UTC · Refresh token family replayed from foreign ASN-20473"),
            (104, "14:02:15 UTC · Privilege scope elevation attempt blocked — investigation opened"),
        ]
        for idx, (start_f, line_txt) in enumerate(rows):
            if frame >= start_f:
                draw.text((92, card_top + 92 + idx * 22), line_txt, font=F_MONO, fill=TEXT_SEC)

    return img


def render_investigation_and_hindsight(frame: int) -> Image.Image:
    """Frames 135..300: Investigation Topology -> Hindsight Recall & Evidence Arcs -> Simulated Response -> Calm Closing."""
    img = Image.new("RGB", (W, H), BG_MAIN)
    draw = ImageDraw.Draw(img)

    # Subtle 48px architectural coordinate grid
    for gx in range(48, W, 64):
        draw.line((gx, 66, gx, H), fill=(21, 23, 28), width=1)
    for gy in range(66, H, 64):
        draw.line((0, gy, W, gy), fill=(21, 23, 28), width=1)

    # Top Header
    draw.rectangle((0, 0, W, 64), fill=BG_SEC)
    draw.line((0, 64, W, 64), fill=BORDER, width=2)
    draw.text((34, 20), "SENTINEL DIGITAL INVESTIGATION  ·  inc-sim-2041  ·  SIMULATED INCIDENT", font=F_MONO_B, fill=TITANIUM)

    resolved = frame >= 265
    badge_col = SEM_OK if resolved else INDIGO
    badge_txt = "CONTAINED (SIMULATED)" if resolved else "HINDSIGHT ACTIVE"
    rounded_panel(draw, (W - 290, 14, W - 32, 50), BG_SURF, outline=badge_col, r=8, width=2)
    draw.text((W - 266, 22), badge_txt, font=F_MONO_B, fill=TEXT_PRI)

    # Left Column: Observed Timeline & Affected Service
    rounded_panel(draw, (34, 92, 396, 514), BG_SURF, outline=BORDER, r=12)
    draw.text((56, 114), "Observed Evidence", font=F_H3, fill=TEXT_PRI)
    draw.line((56, 148, 374, 148), fill=BORDER, width=1)

    ev_items = [
        (135, "Target service", "auth-edge (EU-West)", SEM_CRIT),
        (146, "Trigger event", "OAuth consent lure click", SEM_WARN),
        (158, "Token anomaly", "Refresh family reused on ASN-20473", SEM_CRIT),
        (170, "Blast scope", "1 session · isolated safely", TITANIUM),
    ]
    for idx, (sf, lbl, val, col) in enumerate(ev_items):
        if frame >= sf:
            y0 = 166 + idx * 78
            draw.ellipse((58, y0 + 8, 68, y0 + 18), fill=col)
            draw.text((80, y0 + 2), lbl, font=F_MONO, fill=TEXT_MUT)
            draw.text((80, y0 + 26), val, font=F_BODY, fill=TEXT_PRI)

    # Center Topology Node (inc-sim-2041)
    cx, cy = 595, 305
    ring_col = SEM_OK if resolved else SEM_CRIT
    draw.ellipse((cx - 88, cy - 88, cx + 88, cy + 88), fill=BG_SURF, outline=ring_col, width=3)
    draw.ellipse((cx - 64, cy - 64, cx + 64, cy + 64), fill=BG_ELEV, outline=BORDER, width=2)
    draw.text((cx - 46, cy - 22), "inc-2041", font=F_H3, fill=TEXT_PRI)
    draw.text((cx - 48, cy + 8), "Token Replay" if not resolved else "Revoked", font=F_MONO, fill=ring_col)

    # Hindsight Arcs + Verified History Cards (Frames 193+)
    mem1_center = (826, 198)
    mem2_center = (826, 412)
    if frame < 193:
        rounded_panel(draw, (810, 240, W - 34, 372), BG_SURF, outline=INDIGO, r=12)
        draw.text((836, 272), "Querying Hindsight Cloud...", font=F_H3, fill=INDIGO)
        draw.text((836, 308), "Searching verified historical fixes & failed attempts", font=F_BODY, fill=TEXT_SEC)
    else:
        arc_p = ease_out_cubic((frame - 193) / 22.0)
        draw_bezier_arc(draw, (cx + 88, cy - 16), (712, 200), mem1_center, INDIGO, arc_p, width=4)
        draw_bezier_arc(draw, (cx + 88, cy + 16), (712, 415), mem2_center, TITANIUM, arc_p, width=3)

        if frame >= 205:
            # Verified Match Card
            rounded_panel(draw, (826, 94, W - 34, 286), BG_SURF, outline=INDIGO, r=12, width=2)
            draw.text((848, 112), "mem_sim_101  ·  94% MATCH  ·  VERIFIED", font=F_MONO_B, fill=SEM_OK)
            draw.text((848, 146), "OAuth Token Replay Fix", font=F_H3, fill=TEXT_PRI)
            draw.text((848, 182), "Rotate signing key and revoke active", font=F_BODY, fill=TEXT_SEC)
            draw.text((848, 208), "refresh token family immediately.", font=F_BODY, fill=TEXT_SEC)
            rounded_panel(draw, (848, 242, 1020, 272), BG_ELEV, outline=SEM_OK, r=6, width=1)
            draw.text((862, 248), "Verified by SRE", font=F_MONO, fill=SEM_OK)

        if frame >= 218:
            # Failed Fix Warning Card
            rounded_panel(draw, (826, 314, W - 34, 514), BG_SURF, outline=SEM_WARN, r=12, width=2)
            draw.text((848, 334), "mem_sim_102  ·  FAILED FIX WARNING", font=F_MONO_B, fill=SEM_WARN)
            draw.text((848, 368), "IP Block Alone Insufficient", font=F_H3, fill=TEXT_PRI)
            draw.text((848, 404), "Prior IP block failed after attacker", font=F_BODY, fill=TEXT_SEC)
            draw.text((848, 430), "rotated exit POP with valid refresh.", font=F_BODY, fill=TEXT_SEC)
            rounded_panel(draw, (848, 464, 1044, 494), BG_ELEV, outline=SEM_WARN, r=6, width=1)
            draw.text((862, 470), "Avoid standalone ban", font=F_MONO, fill=SEM_WARN)

    # Bottom AI Synthesis & Simulated Response Bar (Frames 222..300)
    if frame >= 222:
        rounded_panel(
            draw,
            (34, 540, W - 34, 686),
            BG_ELEV,
            outline=SEM_OK if resolved else INDIGO,
            r=12,
            width=2,
        )
        draw.text(
            (60, 560),
            "RECOMMENDED RESPONSE (AI HYPOTHESIS SUPPORTED BY mem_sim_101)",
            font=F_MONO_B,
            fill=SEM_OK if resolved else INDIGO,
        )
        draw.text(
            (60, 590),
            "Revoke refresh token family on auth-edge & rotate OAuth signing key",
            font=F_H2,
            fill=TEXT_PRI,
        )
        status_label = "Simulated containment complete · Session protection restored" if resolved else "Awaiting operator confirmation in Response Center"
        draw.text((60, 636), status_label, font=F_BODY, fill=SEM_OK if resolved else TEXT_SEC)

    # Smooth cross-dissolve into crisp closing card (Frames 278..300)
    if frame >= 278:
        t = ease_out_cubic((frame - 278) / 18.0)
        end_card = Image.new("RGB", (W, H), BG_MAIN)
        ed = ImageDraw.Draw(end_card)
        draw_brand_s(ed, W * 0.5, 224, scale=1.35, accent=INDIGO)
        # Centered text positioning
        t1 = "SENTINEL AI"
        b1 = ed.textbbox((0, 0), t1, font=F_H1)
        ed.text(((W - (b1[2] - b1[0])) * 0.5, 308), t1, font=F_H1, fill=TEXT_PRI)

        t2 = "From Incident to Intelligence."
        b2 = ed.textbbox((0, 0), t2, font=F_H2)
        ed.text(((W - (b2[2] - b2[0])) * 0.5, 376), t2, font=F_H2, fill=TITANIUM)

        t3 = "inc-sim-2041 Contained  ·  Evidence Retained in Hindsight Cloud  ·  Simulated"
        b3 = ed.textbbox((0, 0), t3, font=F_MONO)
        ed.text(((W - (b3[2] - b3[0])) * 0.5, 444), t3, font=F_MONO, fill=TEXT_MUT)

        img = Image.blend(img, end_card, t)

    return img


def generate_all(output_dir: str) -> None:
    os.makedirs(output_dir, exist_ok=True)
    for f in range(1, 301):
        frame_img = render_workstation_or_incident(f) if f <= 134 else render_investigation_and_hindsight(f)
        frame_img.save(os.path.join(output_dir, f"scr_{f:04d}.png"), format="PNG", compress_level=1)


def assemble_and_encode(
    screen_dir: str,
    render_dir: str,
    assembled_dir: str,
    video_out: str,
    poster_out: str,
) -> None:
    import shutil
    import subprocess

    ffmpeg_exe = r"C:\Users\nikhi\AppData\Local\ms-playwright\ffmpeg-1013\ffmpeg-win64.exe"
    os.makedirs(assembled_dir, exist_ok=True)
    def _find_render_frame(idx: int) -> str:
        jpg = os.path.join(render_dir, f"frame_{idx:04d}.jpg")
        if os.path.exists(jpg):
            return jpg
        return os.path.join(render_dir, f"frame_{idx:04d}.png")

    for f in range(1, 301):
        dst = os.path.join(assembled_dir, f"seq_{f:04d}.png")
        if f <= 179:
            src = _find_render_frame(f)
            if src.endswith(".jpg"):
                Image.open(src).convert("RGB").save(dst, format="PNG", compress_level=1)
            else:
                shutil.copyfile(src, dst)
        else:
            shutil.copyfile(os.path.join(screen_dir, f"scr_{f:04d}.png"), dst)

    os.makedirs(os.path.dirname(video_out), exist_ok=True)
    os.makedirs(os.path.dirname(poster_out), exist_ok=True)
    shutil.copyfile(os.path.join(screen_dir, "scr_0300.png"), poster_out)

    # Encode assembled sequence cleanly via Blender 4.2 built-in FFmpeg H.264 sequencer
    vse_script = os.path.join(os.path.dirname(assembled_dir), "_encode_vse.py")
    with open(vse_script, "w", encoding="utf-8") as fh:
        fh.write(
            f"""import os, bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 24
scene.frame_start = 1
scene.frame_end = 300
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.resolution_percentage = 100
scene.view_settings.view_transform = "Standard"
scene.render.image_settings.file_format = "FFMPEG"
scene.render.ffmpeg.format = "MPEG4"
scene.render.ffmpeg.codec = "H264"
scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
scene.render.ffmpeg.ffmpeg_preset = "GOOD"
scene.render.filepath = {video_out!r}
se = scene.sequence_editor_create()
files = [{{"name": f"seq_{{i:04d}}.png"}} for i in range(1, 301)]
strip = se.sequences.new_image("NarrativeFrames", os.path.join({assembled_dir!r}, "seq_0001.png"), 1, 1)
for f in files[1:]:
    strip.elements.append(f["name"])
bpy.ops.render.render(animation=True)
"""
        )

    blender_exe = r"D:\Tools\blender-4.2.9\blender.exe"
    subprocess.run([blender_exe, "--background", "--python", vse_script], check=True)
    print(f"Encoded H.264 narrative film -> {video_out} and poster -> {poster_out}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=r"D:\sentinel_ai_blender_assets\story_screen_frames")
    parser.add_argument("--assemble", action="store_true")
    parser.add_argument("--render-dir", default=r"D:\sentinel_ai_blender_assets\story_eevee_frames")
    parser.add_argument("--assembled-dir", default=r"D:\sentinel_ai_blender_assets\assembled_300")
    parser.add_argument("--video-out", default="")
    parser.add_argument("--poster-out", default="")
    args = parser.parse_args()
    if args.assemble:
        assemble_and_encode(args.out, args.render_dir, args.assembled_dir, args.video_out, args.poster_out)
    else:
        generate_all(args.out)
        print(f"Generated 300 1280x720 story screen frames in {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
