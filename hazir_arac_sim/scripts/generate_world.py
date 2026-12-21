#!/usr/bin/env python3
import argparse
import math
import os
import random

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon, Rectangle
import numpy as np
from PIL import Image, ImageDraw
import yaml


SIGN_TYPES = [
    "dur", "girilmez", "saga_donulmez", "sola_donulmez", "ileri_mecburi",
    "donel_kavsak", "yaya_gecidi", "durak", "park", "park_yasak",
]

TL_LAYOUT = {
    "tl_main": {
        "center": (54.0, 38.0),
        "primary_heads": [
            ("ns_s", 58.6, 33.4, -math.pi / 2.0),  # NB araca bakar (-Y)
            ("ns_n", 49.4, 42.6,  math.pi / 2.0),  # SB araca bakar (+Y)
        ],
        "secondary_heads": [
            ("ew_w", 49.4, 33.4,  math.pi),        # EB araca bakar (-X)
            ("ew_e", 58.6, 42.6,  0.0),            # WB araca bakar (+X)
        ],
    },
    "tl_crosswalk": {
        "center": (72.0, 38.0),
        "primary_heads": [
            ("cw_e", 69.4, 33.4, math.pi),         # EB araca bakar (-X)
            ("cw_w", 74.6, 42.6, 0.0),             # WB araca bakar (+X)
        ],
        "secondary_heads": [],
    },
    "tl_north": {
        "center": (54.0, 86.0),
        "primary_heads": [
            ("ew_w", 49.2, 81.4,  math.pi),        # EB araca bakar (-X)
            ("ew_e", 58.8, 90.35, 0.0),            # WB araca bakar (+X)
        ],
        "secondary_heads": [
            ("s_nb", 58.8, 81.4, -math.pi / 2.0),  # NB araca bakar (-Y)
        ],
    },
}


def generate_parking_states(p_cfg):
    rng = random.Random(p_cfg["seed"])
    n = p_cfg["spot_count"]
    while True:
        states = [rng.choice(["park_edilebilir", "park_yasak"]) for _ in range(n)]
        if (
            states.count("park_edilebilir") >= p_cfg["min_free"]
            and states.count("park_yasak") >= p_cfg["min_forbidden"]
        ):
            return states


def build_barrier_polyline(cfg):
    off = cfg["perimeter_barrier"]["offset_from_road_center"]
    arc = cfg["arcs"][0]
    cx, cy, R = arc["cx"], arc["cy"], arc["radius"] + off
    pts = []
    for deg in np.linspace(180.0, 90.0, 36):
        rad = math.radians(deg)
        pts.append((cx + R * math.cos(rad), cy + R * math.sin(rad)))
    pts.append((118.0 + off, 86.0 + off))
    pts.append((118.0 + off, 10.0 - off))
    dx, dy = 22.0, -28.0
    L = math.hypot(dx, dy)
    nx, ny = dy / L, -dx / L
    p1x, p1y = 10.0 + nx * off, 38.0 + ny * off
    p2x, p2y = 32.0 + nx * off, 10.0 + ny * off
    t_south = ((10.0 - off) - p1y) / (p2y - p1y)
    pts.append((p1x + t_south * (p2x - p1x), 10.0 - off))
    t_west = ((10.0 - off) - p1x) / (p2x - p1x)
    pts.append((10.0 - off, p1y + t_west * (p2y - p1y)))
    pts.append((10.0 - off, 56.0))
    return pts


def point_in_junction(x, y, junctions):
    return any(math.hypot(x - j["x"], y - j["y"]) < j["clear_radius"] for j in junctions)


def validate_config(cfg):
    W = cfg["world"]["width"]
    H = cfg["world"]["height"]
    R = cfg["arcs"][0]["radius"]
    tn_h = cfg["tunnel"]["inner_height"]
    tn_len = R * math.radians(abs(cfg["tunnel"]["end_deg"] - cfg["tunnel"]["start_deg"]))
    rb = cfg["roundabout"]
    tl_main = cfg["traffic_lights"][0]
    sep = math.hypot(rb["cx"] - tl_main["x"], rb["cy"] - tl_main["y"])
    tw = int(round(W / cfg["world"]["tile_grid"][0] * 100.0 / cfg["world"]["tile_resolution_cm_px"]))
    th = int(round(H / cfg["world"]["tile_grid"][1] * 100.0 / cfg["world"]["tile_resolution_cm_px"]))
    print("=== Parkur Kural Kontrolleri ===")
    print(f"Alan: {W} m x {H} m (sinir: 90-150 x 70-120)")
    print(f"NW kavis: R={R} m (>= 25 m) | Tunel uzunluk={tn_len:.2f} m, yukseklik={tn_h} m (>= 4.5 m)")
    print(f"4-yollu <-> Donel kavsak mesafesi: {sep:.2f} m")
    print(f"Karolar: {cfg['world']['tile_grid']} -> her biri {tw}x{th} px ({cfg['world']['tile_resolution_cm_px']} cm/px)")


def render_preview(cfg, states, out_path):
    W, H = cfg["world"]["width"], cfg["world"]["height"]
    RW = cfg["world"]["road_width"]
    HALF = RW / 2.0
    asphalt, grass = "#34383d", "#76a05e"

    fig, ax = plt.subplots(figsize=(14.4, 10.8), dpi=100)
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.set_aspect("equal")
    ax.set_facecolor(grass)

    nx_t, ny_t = cfg["world"]["tile_grid"]
    for i in range(1, nx_t):
        ax.axvline(i * W / nx_t, color="#5e8249", ls=":", lw=0.7, zorder=1)
    for j in range(1, ny_t):
        ax.axhline(j * H / ny_t, color="#5e8249", ls=":", lw=0.7, zorder=1)

    def draw_road_rect(x1, y1, x2, y2, width=RW, color=asphalt, z=2):
        dx, dy = x2 - x1, y2 - y1
        L = math.hypot(dx, dy)
        nx, ny = -dy / L * (width / 2.0), dx / L * (width / 2.0)
        ax.add_patch(Polygon(
            [(x1 + nx, y1 + ny), (x2 + nx, y2 + ny), (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)],
            closed=True, facecolor=color, edgecolor="none", zorder=z,
        ))

    def draw_arc(cx, cy, R, a1, a2, width=RW, color=asphalt, z=2):
        ts = np.linspace(math.radians(a1), math.radians(a2), 160)
        r_in, r_out = R - width / 2.0, R + width / 2.0
        pts = [(cx + r_out * math.cos(t), cy + r_out * math.sin(t)) for t in ts]
        pts += [(cx + r_in * math.cos(t), cy + r_in * math.sin(t)) for t in reversed(ts)]
        ax.add_patch(Polygon(pts, closed=True, facecolor=color, edgecolor="none", zorder=z))

    for r in cfg["roads"]:
        draw_road_rect(*r["p1"], *r["p2"])
    for j in cfg["junctions"]:
        ax.add_patch(Circle((j["x"], j["y"]), HALF, facecolor=asphalt, edgecolor="none", zorder=2))
    for px, py in ((10.0, 56.0), (40.0, 86.0)):
        ax.add_patch(Circle((px, py), HALF, facecolor=asphalt, edgecolor="none", zorder=2))
    for a in cfg["arcs"]:
        draw_arc(a["cx"], a["cy"], a["radius"], a["start_deg"], a["end_deg"])

    rb = cfg["roundabout"]
    draw_arc(rb["cx"], rb["cy"], rb["ring_radius"], 0, 360)
    ax.add_patch(Circle((rb["cx"], rb["cy"]), rb["island_radius"], facecolor=grass, edgecolor="white", lw=1.2, zorder=5))

    for bs in cfg["bus_stops"]:
        if bs["orientation"] == "horizontal":
            draw_road_rect(bs["cx"] - bs["bay_len"] / 2.0, bs["cy"], bs["cx"] + bs["bay_len"] / 2.0, bs["cy"], width=bs["bay_depth"])
        else:
            draw_road_rect(bs["cx"], bs["cy"] - bs["bay_len"] / 2.0, bs["cx"], bs["cy"] + bs["bay_len"] / 2.0, width=bs["bay_depth"])

    pk = cfg["parking"]
    ax.add_patch(Rectangle((pk["x_min"], pk["y_min"]), pk["x_max"] - pk["x_min"], pk["y_max"] - pk["y_min"],
                           facecolor=asphalt, edgecolor="white", lw=1.0, zorder=2))

    junctions = cfg["junctions"]
    dash, gap = cfg["world"]["dash_length"], cfg["world"]["dash_gap"]
    cw = cfg["crosswalk"]
    cl = cfg["closed_road"]

    for r in cfg["roads"]:
        if r["role"] == "access":
            continue
        x1, y1 = r["p1"]
        x2, y2 = r["p2"]
        L = math.hypot(x2 - x1, y2 - y1)
        ux, uy = (x2 - x1) / L, (y2 - y1) / L
        s = 0.0
        while s < L:
            s_end = min(s + dash, L)
            mx, my = x1 + ux * (s + s_end) / 2.0, y1 + uy * (s + s_end) / 2.0
            in_dead = (r["id"] == "closed_stub" and mx < cl["barrier_x"])
            in_rb = (r["id"].startswith("rb_") and math.hypot(mx - rb["cx"], my - rb["cy"]) < rb["ring_radius"] + HALF + 0.5)
            in_cw = (r["id"] == "cross_mid" and abs(mx - cw["x"]) < cw["width"] / 2.0 + 0.8)
            if not point_in_junction(mx, my, junctions) and not in_dead and not in_rb and not in_cw:
                ax.plot([x1 + ux * s, x1 + ux * s_end], [y1 + uy * s, y1 + uy * s_end], color="white", lw=1.1, zorder=4)
            s += dash + gap

    for a in cfg["arcs"]:
        ts = np.linspace(math.radians(a["start_deg"]), math.radians(a["end_deg"]), 120)
        for rr, lw in ((a["radius"], 1.2), (a["radius"] - HALF + 0.15, 0.8), (a["radius"] + HALF - 0.15, 0.8)):
            ax.plot(a["cx"] + rr * np.cos(ts), a["cy"] + rr * np.sin(ts), color="white", lw=lw, zorder=4)

    ts = np.linspace(0, 2 * math.pi, 160)
    ax.plot(rb["cx"] + rb["ring_radius"] * np.cos(ts), rb["cy"] + rb["ring_radius"] * np.sin(ts), color="white", lw=1.0, zorder=4)

    for k in np.linspace(-HALF + 0.45, HALF - 0.45, 7):
        ax.add_patch(Rectangle((cw["x"] - cw["width"] / 2.0, cw["y"] + k - 0.25), cw["width"], 0.5, facecolor="white", edgecolor="none", zorder=4))

    for i, st in enumerate(states):
        sx = pk["spot_start_x"] + i * pk["spot_spacing"]
        fc = "#2466a8" if st == "park_edilebilir" else "#a83232"
        lbl = "P" if st == "park_edilebilir" else "X"
        ax.add_patch(Rectangle((sx, pk["spot_y"]), pk["spot_width"], pk["spot_depth"], facecolor=fc, edgecolor="white", lw=1.0, zorder=4))
        ax.text(sx + pk["spot_width"] / 2.0, pk["spot_y"] + pk["spot_depth"] / 2.0, lbl, color="white", ha="center", va="center", fontsize=9, fontweight="bold", zorder=5)

    tn = cfg["tunnel"]
    arc0 = cfg["arcs"][0]
    draw_arc(arc0["cx"], arc0["cy"], arc0["radius"], tn["start_deg"], tn["end_deg"], width=RW + 2 * tn["wall_thickness"] + 0.5, color="#1b3f8b", z=7)
    ax.text(17.5, 77.5, "Tünel (virajda, H=5.0 m)", color="white", fontsize=8.5, fontweight="bold", ha="center", va="center", rotation=42, zorder=8)

    ax.add_patch(Rectangle((cl["barrier_x"] - 0.4, cl["barrier_y"] - HALF - 0.2), 0.8, RW + 0.4, facecolor="#d62828", edgecolor="white", lw=1.2, zorder=7))
    ax.text(cl["barrier_x"] - 1.2, cl["barrier_y"] + 4.9, "Kapalı Yol\n(Bariyer + Girilmez)", color="#fff3f3", fontsize=7.5, fontweight="bold", ha="center",
            bbox=dict(boxstyle="round,pad=0.2", fc="#9b1c1c", ec="white", lw=0.6), zorder=9)

    bpts = build_barrier_polyline(cfg)
    seg_len = cfg["perimeter_barrier"]["segment_length"]
    for i in range(len(bpts) - 1):
        x1, y1 = bpts[i]
        x2, y2 = bpts[i + 1]
        L = math.hypot(x2 - x1, y2 - y1)
        if L < 1e-6:
            continue
        n_seg = max(1, int(round(L / seg_len)))
        for k in range(n_seg):
            t0, t1 = k / n_seg, (k + 1) / n_seg
            col = "#d62828" if (i + k) % 2 == 0 else "#ffffff"
            ax.plot([x1 + (x2 - x1) * t0, x1 + (x2 - x1) * t1], [y1 + (y2 - y1) * t0, y1 + (y2 - y1) * t1], color=col, lw=4.2, solid_capstyle="butt", zorder=8)

    for tl_id, info in TL_LAYOUT.items():
        for _, hx, hy, _ in info["primary_heads"] + info["secondary_heads"]:
            ax.add_patch(Rectangle((hx - 0.55, hy - 1.1), 1.1, 2.2, facecolor="#1a1a1a", edgecolor="white", lw=0.6, zorder=9))
            for k, col in enumerate(("#ff3b30", "#ffcc00", "#34c759")):
                ax.add_patch(Circle((hx, hy + 0.62 - k * 0.62), 0.25, facecolor=col, zorder=10))

    m_colors = {"BN": "#15803d", "YA": "#d97706", "YB": "#c2410c", "DN": "#4338ca"}
    for key in ("BN", "YA", "YB", "DN"):
        m = cfg["mission"][key]
        ax.add_patch(Circle((m["x"], m["y"]), 2.2, facecolor=m_colors[key], edgecolor="white", lw=1.6, zorder=11))
        ax.text(m["x"], m["y"], key, color="white", fontsize=8.5, fontweight="bold", ha="center", va="center", zorder=12)

    ax.text(54.0, 45.2, "4 Yollu Sinyalize Kavşak (tl_main)", ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="white",
            bbox=dict(boxstyle="round,pad=0.2", fc="#1f2937", alpha=0.85, ec="none"), zorder=12)
    ax.text(90.0, 62.0, "Dönel\nKavşak", ha="center", va="center", fontsize=7.5, fontweight="bold", color="white", zorder=12)
    ax.text(72.0, 31.8, "Yaya Geçidi + tl_crosswalk", ha="center", va="top", fontsize=7.3, fontweight="bold", color="white",
            bbox=dict(boxstyle="round,pad=0.2", fc="#1f2937", alpha=0.85, ec="none"), zorder=12)
    ax.text(54.0, 93.4, "Kuzey Işıklı T-Kavşak (tl_north)", ha="center", va="center", fontsize=7.3, fontweight="bold", color="white",
            bbox=dict(boxstyle="round,pad=0.2", fc="#1f2937", alpha=0.85, ec="none"), zorder=12)
    ax.text(93.0, 31.2, f"Otopark (6 yer, seed={pk['seed']})  P={states.count('park_edilebilir')} / X={states.count('park_yasak')}",
            ha="center", va="bottom", fontsize=7.2, fontweight="bold", color="white",
            bbox=dict(boxstyle="round,pad=0.2", fc="#1e3a8a", alpha=0.85, ec="none"), zorder=12)
    ax.text(72.0, 76.5, "Durak 1 (YA)", ha="center", va="top", fontsize=7.3, fontweight="bold", color="#fef3c7",
            bbox=dict(boxstyle="round,pad=0.15", fc="#92400e", ec="none"), zorder=12)
    ax.text(106.8, 24.0, "Durak 2\n(YB)", ha="right", va="center", fontsize=7.0, fontweight="bold", color="#ffedd5",
            bbox=dict(boxstyle="round,pad=0.15", fc="#9a3412", ec="none"), zorder=12)
    ax.text(32.0, 29.5, "Durak 3 (Yedek)", ha="center", va="top", fontsize=7.3, fontweight="bold", color="white",
            bbox=dict(boxstyle="round,pad=0.15", fc="#1e40af", ec="none"), zorder=12)
    ax.text(15.0, 17.5, "Eğik SW\nKenar\n(35.6 m)", ha="center", va="center", fontsize=7.5, fontweight="bold", color="white",
            bbox=dict(boxstyle="round,pad=0.2", fc="#374151", alpha=0.85, ec="none"), zorder=12)
    ax.text(106.0, 93.4, "Çevre Bariyeri (Jersey 0.81 m)", ha="center", va="center", fontsize=7.3, fontweight="bold", color="white",
            bbox=dict(boxstyle="round,pad=0.18", fc="#991b1b", ec="white", lw=0.5), zorder=12)

    ax.set_title("hazir_arac_sim — Özgün Parkur Önizleme (128 m × 96 m, 4×3 Karo, 2.0 cm/px)", fontsize=13, fontweight="bold", pad=10)
    ax.set_xlabel("X (metre)")
    ax.set_ylabel("Y (metre)")
    plt.tight_layout()
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    plt.savefig(out_path, dpi=100)
    plt.close()


def generate_asphalt_tiles(cfg, tex_dir):
    W_M, H_M = cfg["world"]["width"], cfg["world"]["height"]
    NX, NY = cfg["world"]["tile_grid"]
    cm_px = cfg["world"]["tile_resolution_cm_px"]
    TILE_W, TILE_H = W_M / NX, H_M / NY
    PX = int(round(TILE_W * 100.0 / cm_px))  # 1600
    PY = int(round(TILE_H * 100.0 / cm_px))  # 1600
    PPM = PX / TILE_W

    RW = cfg["world"]["road_width"]
    HALF = RW / 2.0
    LW = cfg["world"]["edge_line_width"]

    GRASS = (108, 146, 86)
    ASPHALT = (52, 55, 60)
    CURB = (165, 168, 172)
    WHITE = (242, 242, 242)

    def w2p(x, y):
        return (x * PPM, (H_M - y) * PPM)

    def poly_pts(pts):
        return [w2p(x, y) for x, y in pts]

    def road_poly(x1, y1, x2, y2, width):
        dx, dy = x2 - x1, y2 - y1
        L = math.hypot(dx, dy)
        nx, ny = -dy / L * (width / 2.0), dx / L * (width / 2.0)
        return [(x1 + nx, y1 + ny), (x2 + nx, y2 + ny), (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)]

    def arc_poly(cx, cy, R, a1, a2, width, steps=200):
        ts = np.linspace(math.radians(a1), math.radians(a2), steps)
        r_in, r_out = R - width / 2.0, R + width / 2.0
        pts = [(cx + r_out * math.cos(t), cy + r_out * math.sin(t)) for t in ts]
        pts += [(cx + r_in * math.cos(t), cy + r_in * math.sin(t)) for t in reversed(ts)]
        return pts

    def cbox(cx, cy, r):
        x0, y0 = w2p(cx - r, cy + r)
        x1, y1 = w2p(cx + r, cy - r)
        return [x0, y0, x1, y1]

    img = Image.new("RGB", (NX * PX, NY * PY), GRASS)
    d = ImageDraw.Draw(img)

    roads = cfg["roads"]
    junctions = cfg["junctions"]
    arcs = cfg["arcs"]
    rb = cfg["roundabout"]
    bus_stops = cfg["bus_stops"]
    pk = cfg["parking"]
    cw = cfg["crosswalk"]
    cl = cfg["closed_road"]

    # 1. Kaldirim kenarlari + asfalt govde
    for pad, col in ((0.5, CURB), (0.0, ASPHALT)):
        for r in roads:
            d.polygon(poly_pts(road_poly(*r["p1"], *r["p2"], RW + pad)), fill=col)
        for j in junctions:
            d.ellipse(cbox(j["x"], j["y"], HALF + pad / 2.0), fill=col)
        for px_c, py_c in ((10.0, 56.0), (40.0, 86.0)):
            d.ellipse(cbox(px_c, py_c, HALF + pad / 2.0), fill=col)
        for a in arcs:
            d.polygon(poly_pts(arc_poly(a["cx"], a["cy"], a["radius"], a["start_deg"], a["end_deg"], RW + pad)), fill=col)
        d.polygon(poly_pts(arc_poly(rb["cx"], rb["cy"], rb["ring_radius"], 0, 360, RW + pad, 240)), fill=col)
        for bs in bus_stops:
            if bs["orientation"] == "horizontal":
                d.polygon(poly_pts(road_poly(bs["cx"] - bs["bay_len"] / 2.0, bs["cy"], bs["cx"] + bs["bay_len"] / 2.0, bs["cy"], bs["bay_depth"] + pad)), fill=col)
            else:
                d.polygon(poly_pts(road_poly(bs["cx"], bs["cy"] - bs["bay_len"] / 2.0, bs["cx"], bs["cy"] + bs["bay_len"] / 2.0, bs["bay_depth"] + pad)), fill=col)
        x0, y0 = w2p(pk["x_min"] - pad / 2.0, pk["y_max"] + pad / 2.0)
        x1, y1 = w2p(pk["x_max"] + pad / 2.0, pk["y_min"] - pad / 2.0)
        d.rectangle([x0, y0, x1, y1], fill=col)

    # Donel kavsak orta yesil ada
    d.ellipse(cbox(rb["cx"], rb["cy"], rb["island_radius"]), fill=CURB)
    d.ellipse(cbox(rb["cx"], rb["cy"], rb["island_radius"] - 0.25), fill=GRASS)

    # 2. Serit cizgileri (kesikli 1.5/1.5 m, kenar 0.15 m duz)
    dash, gap = cfg["world"]["dash_length"], cfg["world"]["dash_gap"]
    for r in roads:
        if r["role"] == "access":
            continue
        x1, y1 = r["p1"]
        x2, y2 = r["p2"]
        L = math.hypot(x2 - x1, y2 - y1)
        ux, uy = (x2 - x1) / L, (y2 - y1) / L
        nx, ny = -uy, ux

        s = 0.0
        while s < L:
            s_end = min(s + dash, L)
            mx, my = x1 + ux * (s + s_end) / 2.0, y1 + uy * (s + s_end) / 2.0
            in_dead = (r["id"] == "closed_stub" and mx < cl["barrier_x"])
            in_rb = (r["id"].startswith("rb_") and math.hypot(mx - rb["cx"], my - rb["cy"]) < rb["ring_radius"] + HALF + 0.6)
            in_cw = (r["id"] == "cross_mid" and abs(mx - cw["x"]) < cw["width"] / 2.0 + 0.8)
            if not point_in_junction(mx, my, junctions) and not in_dead and not in_rb and not in_cw:
                d.polygon(poly_pts(road_poly(x1 + ux * s, y1 + uy * s, x1 + ux * s_end, y1 + uy * s_end, LW)), fill=WHITE)
            s += dash + gap

        for side in (-1, 1):
            in_span = False
            span_start = 0.0
            step = 0.1
            for k in range(int(L / step) + 2):
                dist = min(k * step, L)
                cx_pt, cy_pt = x1 + ux * dist, y1 + uy * dist
                px = cx_pt + nx * side * (HALF - 0.175)
                py = cy_pt + ny * side * (HALF - 0.175)
                skip = point_in_junction(cx_pt, cy_pt, junctions)
                for bs in bus_stops:
                    if bs["orientation"] == "horizontal" and abs(py - (bs["cy"] + bs["bay_depth"] / 2.0)) < 0.9 and abs(px - bs["cx"]) < bs["bay_len"] / 2.0:
                        skip = True
                    if bs["orientation"] == "vertical" and abs(px - (bs["cx"] + bs["bay_depth"] / 2.0)) < 0.9 and abs(py - bs["cy"]) < bs["bay_len"] / 2.0:
                        skip = True
                if r["id"] == "cross_mid" and side == -1 and abs(px - pk["entrance_x"]) < HALF:
                    skip = True
                if r["id"].startswith("rb_") and math.hypot(cx_pt - rb["cx"], cy_pt - rb["cy"]) < rb["ring_radius"] + HALF + 0.15:
                    skip = True
                if not skip and not in_span:
                    span_start = dist
                    in_span = True
                elif (skip or dist >= L) and in_span:
                    if dist - span_start > 0.2:
                        ex_s = dist if not skip else max(span_start, dist - step)
                        sx1 = x1 + ux * span_start + nx * side * (HALF - 0.175)
                        sy1 = y1 + uy * span_start + ny * side * (HALF - 0.175)
                        sx2 = x1 + ux * ex_s + nx * side * (HALF - 0.175)
                        sy2 = y1 + uy * ex_s + ny * side * (HALF - 0.175)
                        d.polygon(poly_pts(road_poly(sx1, sy1, sx2, sy2, LW)), fill=WHITE)
                    in_span = False

    # 3. Virajda kesintisiz cizgiler (yay boyunca parametrik)
    for a in arcs:
        for rr in (a["radius"], a["radius"] - HALF + 0.175, a["radius"] + HALF - 0.175):
            d.polygon(poly_pts(arc_poly(a["cx"], a["cy"], rr, a["start_deg"], a["end_deg"], LW, 220)), fill=WHITE)

    # 4. Donel kavsak halkasi ve yol-ver kesikli giris cizgileri
    d.polygon(poly_pts(arc_poly(rb["cx"], rb["cy"], rb["island_radius"] + 0.175, 0, 360, LW, 200)), fill=WHITE)
    d.polygon(poly_pts(arc_poly(rb["cx"], rb["cy"], rb["ring_radius"], 0, 360, LW, 200)), fill=WHITE)
    for ang_deg in (0, 90, 180, 270):
        rad = math.radians(ang_deg)
        tx, ty = -math.sin(rad), math.cos(rad)
        ex = rb["cx"] + (rb["ring_radius"] + HALF + 0.35) * math.cos(rad)
        ey = rb["cy"] + (rb["ring_radius"] + HALF + 0.35) * math.sin(rad)
        for off_s in np.arange(-2.8, 2.8, 0.9):
            p1 = (ex + tx * off_s, ey + ty * off_s)
            p2 = (ex + tx * (off_s + 0.48), ey + ty * (off_s + 0.48))
            d.polygon(poly_pts(road_poly(p1[0], p1[1], p2[0], p2[1], 0.32)), fill=WHITE)

    # 5. Yaya gecidi zebra
    for k in np.linspace(-HALF + 0.45, HALF - 0.45, 7):
        d.polygon(poly_pts(road_poly(cw["x"] - cw["width"] / 2.0, cw["y"] + k, cw["x"] + cw["width"] / 2.0, cw["y"] + k, 0.45)), fill=WHITE)

    # 6. Otopark cepleri (icinde yol seridi yok)
    for i in range(pk["spot_count"]):
        sx = pk["spot_start_x"] + i * pk["spot_spacing"]
        sw, sd, sy = pk["spot_width"], pk["spot_depth"], pk["spot_y"]
        d.polygon(poly_pts(road_poly(sx, sy, sx, sy + sd, 0.14)), fill=WHITE)
        d.polygon(poly_pts(road_poly(sx + sw, sy, sx + sw, sy + sd, 0.14)), fill=WHITE)
        d.polygon(poly_pts(road_poly(sx, sy, sx + sw, sy, 0.14)), fill=WHITE)

    # 7. 4x3 = 12 karoya bol (y=0 ust = kuzey, Ogre 1 UV ile birebir uyumlu)
    os.makedirs(tex_dir, exist_ok=True)
    for iy in range(NY):
        for ix in range(NX):
            left = ix * PX
            upper = (NY - 1 - iy) * PY
            tile = img.crop((left, upper, left + PX, upper + PY))
            tile.save(os.path.join(tex_dir, f"tile_{ix}_{iy}.png"))
    print(f"OK: {NX * NY} asfalt karosu ({PX}x{PY} px) -> {tex_dir}")


def write_material_script(cfg, script_path):
    NX, NY = cfg["world"]["tile_grid"]
    lines = []
    for iy in range(NY):
        for ix in range(NX):
            lines.append(f"""material HazirArac/Tile_{ix}_{iy}
{{
  technique
  {{
    pass
    {{
      ambient 0.85 0.85 0.85 1.0
      diffuse 0.90 0.90 0.90 1.0
      specular 0.05 0.05 0.05 1.0 5.0
      texture_unit
      {{
        texture tile_{ix}_{iy}.png
        filtering trilinear
        tex_address_mode clamp
      }}
    }}
  }}
}}
""")
    for st in SIGN_TYPES:
        lines.append(f"""material HazirArac/Sign_{st}
{{
  technique
  {{
    pass
    {{
      ambient 0.95 0.95 0.95 1.0
      diffuse 0.95 0.95 0.95 1.0
      specular 0.05 0.05 0.05 1.0 5.0
      texture_unit
      {{
        texture sign_{st}.png
        filtering trilinear
        tex_address_mode clamp
      }}
    }}
  }}
}}
""")
    os.makedirs(os.path.dirname(script_path), exist_ok=True)
    with open(script_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"OK: Materyal dosyasi yazildi -> {script_path}")


def box_visual(name, pose, size, rgba):
    r, g, b, a = rgba
    return f"""        <visual name="{name}">
          <pose>{pose}</pose>
          <geometry><box><size>{size}</size></box></geometry>
          <material>
            <ambient>{r} {g} {b} {a}</ambient>
            <diffuse>{r} {g} {b} {a}</diffuse>
            <specular>0.05 0.05 0.05 1</specular>
          </material>
        </visual>"""


def box_collision(name, pose, size):
    return f"""        <collision name="{name}">
          <pose>{pose}</pose>
          <geometry><box><size>{size}</size></box></geometry>
        </collision>"""


def build_sign_sdf(name, sign_type, x, y, normal_yaw, board_size=0.85, pole_h=2.2):
    nx, ny = math.cos(normal_yaw), math.sin(normal_yaw)
    plane_yaw = normal_yaw + math.pi / 2.0
    board_z = pole_h + board_size / 2.0 - 0.15
    bx, by = x - nx * 0.03, y - ny * 0.03
    px, py = x - nx * 0.05, y - ny * 0.05
    return f"""    <model name="sign_{name}">
      <static>true</static>
      <link name="link">
        <visual name="pole_vis">
          <pose>{px:.3f} {py:.3f} {pole_h / 2.0:.3f} 0 0 0</pose>
          <geometry><cylinder><radius>0.035</radius><length>{pole_h:.3f}</length></cylinder></geometry>
          <material>
            <ambient>0.45 0.47 0.50 1</ambient>
            <diffuse>0.55 0.57 0.60 1</diffuse>
          </material>
        </visual>
        <collision name="pole_col">
          <pose>{px:.3f} {py:.3f} {pole_h / 2.0:.3f} 0 0 0</pose>
          <geometry><cylinder><radius>0.04</radius><length>{pole_h:.3f}</length></cylinder></geometry>
        </collision>
        <visual name="back_vis">
          <pose>{bx:.3f} {by:.3f} {board_z:.3f} 0 0 {normal_yaw:.4f}</pose>
          <geometry><box><size>0.04 {board_size:.3f} {board_size:.3f}</size></box></geometry>
          <material>
            <ambient>0.38 0.40 0.42 1</ambient>
            <diffuse>0.42 0.44 0.46 1</diffuse>
          </material>
        </visual>
        <visual name="face_vis">
          <pose>{x:.3f} {y:.3f} {board_z:.3f} 1.5707963 0 {plane_yaw:.4f}</pose>
          <geometry><plane><normal>0 0 1</normal><size>{board_size:.3f} {board_size:.3f}</size></plane></geometry>
          <material>
            <script>
              <uri>model://hazir_arac_assets/materials/scripts</uri>
              <uri>model://hazir_arac_assets/materials/textures</uri>
              <name>HazirArac/Sign_{sign_type}</name>
            </script>
          </material>
        </visual>
      </link>
    </model>"""


def build_traffic_lights_sdf():
    parts = []
    # Statik direkler, siyah kutular ve koyu kapali lamba yuvasi
    static_items = []
    lens_models = []
    colors = [
        ("red",    3.58, (1.0, 0.06, 0.06, 1.0)),
        ("yellow", 3.20, (1.0, 0.85, 0.02, 1.0)),
        ("green",  2.82, (0.06, 1.0, 0.16, 1.0)),
    ]

    for tl_id, info in TL_LAYOUT.items():
        cx, cy = info["center"]
        all_groups = [("primary", info["primary_heads"], "green")]
        if info["secondary_heads"]:
            all_groups.append(("secondary", info["secondary_heads"], "red"))

        for grp_name, heads, init_on in all_groups:
            for h_id, hx, hy, yaw in heads:
                ux, uy = math.cos(yaw), math.sin(yaw)
                # Direk + siyah kutu + 3 koyu kapali lens
                static_items.append(f"""        <visual name="pole_{tl_id}_{h_id}">
          <pose>{hx:.3f} {hy:.3f} 1.45 0 0 0</pose>
          <geometry><cylinder><radius>0.06</radius><length>2.9</length></cylinder></geometry>
          <material><ambient>0.18 0.19 0.21 1</ambient><diffuse>0.22 0.24 0.26 1</diffuse></material>
        </visual>
        <collision name="pole_col_{tl_id}_{h_id}">
          <pose>{hx:.3f} {hy:.3f} 1.45 0 0 0</pose>
          <geometry><cylinder><radius>0.07</radius><length>2.9</length></cylinder></geometry>
        </collision>
        <visual name="box_{tl_id}_{h_id}">
          <pose>{hx:.3f} {hy:.3f} 3.20 0 0 {yaw:.4f}</pose>
          <geometry><box><size>0.34 0.44 1.24</size></box></geometry>
          <material><ambient>0.08 0.08 0.09 1</ambient><diffuse>0.10 0.10 0.12 1</diffuse></material>
        </visual>""")
                for cname, cz, _ in colors:
                    static_items.append(f"""        <visual name="off_{tl_id}_{h_id}_{cname}">
          <pose>{hx + ux * 0.18:.3f} {hy + uy * 0.18:.3f} {cz:.2f} 0 1.5707963 {yaw:.4f}</pose>
          <geometry><cylinder><radius>0.125</radius><length>0.03</length></cylinder></geometry>
          <material><ambient>0.12 0.12 0.12 1</ambient><diffuse>0.15 0.15 0.15 1</diffuse></material>
        </visual>""")

            # Her renk icin tek bir kinematik, yercekimsiz, carpismasiz lamba grubu
            for cname, cz, (r, g, b, a) in colors:
                init_z = 0.0 if cname == init_on else -20.0
                model_name = f"tl_{tl_id}_{grp_name}_{cname}"
                vis_blocks = []
                for h_id, hx, hy, yaw in heads:
                    ux, uy = math.cos(yaw), math.sin(yaw)
                    dx = hx + ux * 0.205 - cx
                    dy = hy + uy * 0.205 - cy
                    vis_blocks.append(f"""        <visual name="lens_{h_id}">
          <pose>{dx:.3f} {dy:.3f} {cz:.2f} 0 1.5707963 {yaw:.4f}</pose>
          <geometry><cylinder><radius>0.135</radius><length>0.04</length></cylinder></geometry>
          <material>
            <ambient>{r} {g} {b} {a}</ambient>
            <diffuse>{r} {g} {b} {a}</diffuse>
            <emissive>{r} {g} {b} {a}</emissive>
          </material>
        </visual>""")
                lens_models.append(f"""    <model name="{model_name}">
      <static>false</static>
      <pose>{cx:.3f} {cy:.3f} {init_z:.1f} 0 0 0</pose>
      <link name="link">
        <gravity>0</gravity>
        <kinematic>1</kinematic>
        <inertial>
          <mass>0.1</mass>
          <inertia><ixx>0.001</ixx><iyy>0.001</iyy><izz>0.001</izz><ixy>0</ixy><ixz>0</ixz><iyz>0</iyz></inertia>
        </inertial>
{chr(10).join(vis_blocks)}
      </link>
    </model>""")

    parts.append(f"""    <model name="traffic_light_poles">
      <static>true</static>
      <link name="link">
{chr(10).join(static_items)}
      </link>
    </model>""")
    parts.extend(lens_models)
    return "\n".join(parts)


def generate_world_sdf(cfg, states, world_path):
    W, H = cfg["world"]["width"], cfg["world"]["height"]
    NX, NY = cfg["world"]["tile_grid"]
    TILE_W, TILE_H = W / NX, H / NY
    RW = cfg["world"]["road_width"]
    HALF = RW / 2.0

    models = []

    # 1. Zemin + 12 karo
    tile_visuals = []
    for iy in range(NY):
        for ix in range(NX):
            cx = (ix + 0.5) * TILE_W
            cy = (iy + 0.5) * TILE_H
            tile_visuals.append(f"""        <visual name="tile_{ix}_{iy}">
          <cast_shadows>false</cast_shadows>
          <pose>{cx:.3f} {cy:.3f} 0.0 0 0 0</pose>
          <geometry><plane><normal>0 0 1</normal><size>{TILE_W:.3f} {TILE_H:.3f}</size></plane></geometry>
          <material>
            <script>
              <uri>model://hazir_arac_assets/materials/scripts</uri>
              <uri>model://hazir_arac_assets/materials/textures</uri>
              <name>HazirArac/Tile_{ix}_{iy}</name>
            </script>
          </material>
        </visual>""")

    models.append(f"""    <model name="track_ground">
      <static>true</static>
      <link name="link">
        <collision name="ground_col">
          <pose>{W / 2.0:.3f} {H / 2.0:.3f} 0 0 0 0</pose>
          <geometry><plane><normal>0 0 1</normal><size>220 180</size></plane></geometry>
          <surface>
            <friction><ode><mu>1.0</mu><mu2>1.0</mu2></ode></friction>
          </surface>
        </collision>
        <visual name="outer_grass">
          <cast_shadows>false</cast_shadows>
          <pose>{W / 2.0:.3f} {H / 2.0:.3f} -0.02 0 0 0</pose>
          <geometry><plane><normal>0 0 1</normal><size>220 180</size></plane></geometry>
          <material>
            <ambient>0.38 0.53 0.30 1</ambient>
            <diffuse>0.42 0.57 0.34 1</diffuse>
            <specular>0.0 0.0 0.0 1</specular>
          </material>
        </visual>
{chr(10).join(tile_visuals)}
      </link>
    </model>""")

    # 2. Donel kavsak orta ada (collision yukseklik 0.25 m >= 0.20 m)
    rb = cfg["roundabout"]
    curb_h = cfg["world"]["curb_height"]
    models.append(f"""    <model name="roundabout_island">
      <static>true</static>
      <link name="link">
        <collision name="island_col">
          <pose>{rb['cx']:.3f} {rb['cy']:.3f} {curb_h / 2.0:.3f} 0 0 0</pose>
          <geometry><cylinder><radius>{rb['island_radius']:.3f}</radius><length>{curb_h:.3f}</length></cylinder></geometry>
        </collision>
        <visual name="island_curb">
          <pose>{rb['cx']:.3f} {rb['cy']:.3f} {curb_h / 2.0:.3f} 0 0 0</pose>
          <geometry><cylinder><radius>{rb['island_radius']:.3f}</radius><length>{curb_h:.3f}</length></cylinder></geometry>
          <material><ambient>0.62 0.64 0.66 1</ambient><diffuse>0.68 0.70 0.72 1</diffuse></material>
        </visual>
        <visual name="island_grass">
          <pose>{rb['cx']:.3f} {rb['cy']:.3f} {curb_h + 0.005:.3f} 0 0 0</pose>
          <geometry><cylinder><radius>{rb['island_radius'] - 0.25:.3f}</radius><length>0.01</length></cylinder></geometry>
          <material><ambient>0.38 0.53 0.30 1</ambient><diffuse>0.42 0.57 0.34 1</diffuse></material>
        </visual>
      </link>
    </model>""")

    # 3. Kavisli karanlik tunel (H = 5.0 m >= 4.5 m)
    tn = cfg["tunnel"]
    arc0 = cfg["arcs"][0]
    cx_t, cy_t, R_t = arc0["cx"], arc0["cy"], arc0["radius"]
    t_h = tn["inner_height"]
    wt = tn["wall_thickness"]
    n_seg = 12
    a1, a2 = tn["start_deg"], tn["end_deg"]
    d_ang = (a2 - a1) / n_seg
    r_in_w = R_t - HALF - 0.35
    r_out_w = R_t + HALF + 0.35
    tn_elems = []
    for k in range(n_seg):
        ang = math.radians(a1 + (k + 0.5) * d_ang)
        yaw = ang + math.pi / 2.0
        for label, rr in (("in", r_in_w), ("out", r_out_w)):
            wx = cx_t + rr * math.cos(ang)
            wy = cy_t + rr * math.sin(ang)
            seg_len = 2.0 * rr * math.sin(math.radians(d_ang / 2.0)) + 0.55
            tn_elems.append(box_visual(f"tn_{label}_v_{k}", f"{wx:.3f} {wy:.3f} {t_h / 2.0:.3f} 0 0 {yaw:.4f}", f"{seg_len:.3f} {wt:.3f} {t_h:.3f}", (0.04, 0.04, 0.05, 1)))
            tn_elems.append(box_collision(f"tn_{label}_c_{k}", f"{wx:.3f} {wy:.3f} {t_h / 2.0:.3f} 0 0 {yaw:.4f}", f"{seg_len:.3f} {wt:.3f} {t_h:.3f}"))
        rx = cx_t + R_t * math.cos(ang)
        ry = cy_t + R_t * math.sin(ang)
        r_len = 2.0 * (r_out_w + wt) * math.sin(math.radians(d_ang / 2.0)) + 0.65
        r_wid = (r_out_w - r_in_w) + wt + 0.1
        tn_elems.append(box_visual(f"tn_roof_v_{k}", f"{rx:.3f} {ry:.3f} {t_h + wt / 2.0:.3f} 0 0 {yaw:.4f}", f"{r_len:.3f} {r_wid:.3f} {wt:.3f}", (0.03, 0.03, 0.04, 1)))
        tn_elems.append(box_collision(f"tn_roof_c_{k}", f"{rx:.3f} {ry:.3f} {t_h + wt / 2.0:.3f} 0 0 {yaw:.4f}", f"{r_len:.3f} {r_wid:.3f} {wt:.3f}"))
    models.append(f"""    <model name="nw_tunnel">
      <static>true</static>
      <link name="link">
{chr(10).join(tn_elems)}
      </link>
    </model>""")

    # 4. Kapali yol bariyeri (collision'li)
    cl = cfg["closed_road"]
    models.append(f"""    <model name="closed_road_barrier">
      <static>true</static>
      <link name="link">
{box_visual("closed_v", f"{cl['barrier_x']:.3f} {cl['barrier_y']:.3f} 0.45 0 0 0", f"0.55 {RW + 0.5:.3f} 0.90", (0.82, 0.10, 0.10, 1))}
{box_visual("closed_stripe_v", f"{cl['barrier_x'] + 0.02:.3f} {cl['barrier_y']:.3f} 0.62 0 0 0", f"0.56 {RW + 0.5:.3f} 0.22", (0.95, 0.95, 0.95, 1))}
{box_collision("closed_c", f"{cl['barrier_x']:.3f} {cl['barrier_y']:.3f} 0.45 0 0 0", f"0.55 {RW + 0.5:.3f} 0.90")}
      </link>
    </model>""")

    # 5. Bosluksuz kirmizi-beyaz Jersey cevre bariyeri (0.81 m yukseklik)
    pb = cfg["perimeter_barrier"]
    bpts = build_barrier_polyline(cfg)
    bh, bt, seg_l = pb["height"], pb["thickness"], pb["segment_length"]
    b_elems = []
    idx = 0
    for i in range(len(bpts) - 1):
        x1, y1 = bpts[i]
        x2, y2 = bpts[i + 1]
        L = math.hypot(x2 - x1, y2 - y1)
        if L < 1e-6:
            continue
        yaw = math.atan2(y2 - y1, x2 - x1)
        n_seg = max(1, int(round(L / seg_l)))
        sl = L / n_seg
        for k in range(n_seg):
            t = (k + 0.5) / n_seg
            mx = x1 + (x2 - x1) * t
            my = y1 + (y2 - y1) * t
            col = (0.84, 0.12, 0.12, 1) if idx % 2 == 0 else (0.95, 0.95, 0.95, 1)
            b_elems.append(box_visual(f"jb_v_{idx}", f"{mx:.3f} {my:.3f} {bh / 2.0:.3f} 0 0 {yaw:.4f}", f"{sl + 0.22:.3f} {bt:.3f} {bh:.3f}", col))
            b_elems.append(box_collision(f"jb_c_{idx}", f"{mx:.3f} {my:.3f} {bh / 2.0:.3f} 0 0 {yaw:.4f}", f"{sl + 0.22:.3f} {bt:.3f} {bh:.3f}"))
            idx += 1
    models.append(f"""    <model name="perimeter_jersey_barrier">
      <static>true</static>
      <link name="link">
{chr(10).join(b_elems)}
      </link>
    </model>""")

    # 6. Trafik isiklari (statik direkler + 15 kinematik lamba grubu)
    models.append(build_traffic_lights_sdf())

    # 7. Tum KGM trafik levhalari (surus yonune gore dogru yuzle, aynasiz)
    signs = [
        ("girilmez",      "girilmez",      45.0,  62.0,  0.0),
        ("sola_donulmez", "sola_donulmez", 58.6,  57.2, -math.pi / 2.0),
        ("saga_donulmez", "saga_donulmez", 49.4,  66.8,  math.pi / 2.0),
        ("ileri_mecburi", "ileri_mecburi", 42.5,  90.4,  0.0),
        ("dur_park_exit", "dur",           106.6, 32.0, -math.pi / 2.0),
        ("dur_4way_s",    "dur",           58.6,  31.2, -math.pi / 2.0),
        ("donel_w",       "donel_kavsak",  77.0,  57.2,  math.pi),
        ("donel_e",       "donel_kavsak",  103.0, 66.8,  0.0),
        ("donel_s",       "donel_kavsak",  94.8,  49.0, -math.pi / 2.0),
        ("donel_n",       "donel_kavsak",  85.2,  75.0,  math.pi / 2.0),
        ("yaya_w",        "yaya_gecidi",   66.5,  33.2,  math.pi),
        ("yaya_e",        "yaya_gecidi",   77.5,  42.8,  0.0),
        ("durak_ya",      "durak",         65.6,  78.5,  math.pi),
        ("durak_yb",      "durak",         110.5, 30.2,  math.pi / 2.0),
        ("durak_spare",   "durak",         25.6,  30.5,  math.pi),
    ]
    for s_name, s_type, sx, sy, syaw in signs:
        models.append(build_sign_sdf(s_name, s_type, sx, sy, syaw))

    # Otopark 6 seed'li park / park_yasak levhasi (+Y yonune bakar = giristen gelen araca)
    pk = cfg["parking"]
    for i, st in enumerate(states):
        sx = pk["spot_start_x"] + i * pk["spot_spacing"] + pk["spot_width"] / 2.0
        stype = "park" if st == "park_edilebilir" else "park_yasak"
        models.append(build_sign_sdf(f"park_spot_{i + 1}", stype, sx, 15.1, math.pi / 2.0, board_size=0.80, pole_h=1.55))

    sdf = f"""<?xml version="1.0"?>
<sdf version="1.6">
  <world name="{cfg['world']['name']}">
    <physics type="ode">
      <max_step_size>0.001</max_step_size>
      <real_time_factor>1.0</real_time_factor>
      <real_time_update_rate>1000</real_time_update_rate>
    </physics>

    <scene>
      <ambient>0.55 0.55 0.55 1</ambient>
      <background>0.65 0.78 0.92 1</background>
      <shadows>true</shadows>
    </scene>

    <light type="directional" name="sun">
      <cast_shadows>true</cast_shadows>
      <pose>0 0 80 0 0 0</pose>
      <diffuse>0.85 0.85 0.82 1</diffuse>
      <specular>0.2 0.2 0.2 1</specular>
      <direction>-0.35 0.25 -0.90</direction>
    </light>

{chr(10).join(models)}
  </world>
</sdf>
"""
    os.makedirs(os.path.dirname(world_path), exist_ok=True)
    with open(world_path, "w", encoding="utf-8") as f:
        f.write(sdf)
    print(f"OK: Gazebo dunyasi uretildi -> {world_path}")


def main():
    pkg_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=os.path.join(pkg_dir, "config", "track.yaml"))
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--preview-only", action="store_true")
    args = parser.parse_args()

    with open(args.config, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    if args.seed is not None:
        cfg["parking"]["seed"] = args.seed

    validate_config(cfg)
    states = generate_parking_states(cfg["parking"])
    print(f"Otopark (seed={cfg['parking']['seed']}): P={states.count('park_edilebilir')} / X={states.count('park_yasak')} -> {states}")

    render_preview(cfg, states, os.path.join(pkg_dir, "docs", "preview_top.png"))
    if args.preview_only:
        return

    assets_dir = os.path.join(pkg_dir, "models", "hazir_arac_assets", "materials")
    generate_asphalt_tiles(cfg, os.path.join(assets_dir, "textures"))
    write_material_script(cfg, os.path.join(assets_dir, "scripts", "hazir_arac.material"))
    generate_world_sdf(cfg, states, os.path.join(pkg_dir, "worlds", "generated_track.world"))


if __name__ == "__main__":
    main()
