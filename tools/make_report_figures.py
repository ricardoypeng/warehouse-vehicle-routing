"""Turn experiment JSON into compact data files and SVG figures for the report.

Standard library only, so the repository keeps its zero-dependency CPU path.

Inputs (produced by the commands listed in docs/report/README.md):

- tmp/report/planners.json      planner comparison, road_greedy, 20-100 vehicles
- tmp/report/assignment.json    assignment comparison, 10-40 vehicles
- tmp/report/scaling.json       per-call timing from tools/scaling_profile.py
- tmp/report/ablation_k1.json   MatrixRoutes with candidate_count=1
- tmp/report/sweep_w*.json      MatrixRoutes occupancy_weight sweep

Outputs:

- docs/report/data/*.json       compact summaries used in the report tables
- docs/report/figures/*.svg     figures referenced by REPORT.md
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from framework.runtime import bootstrap

bootstrap()

from framework.backend.config import Config
from framework.backend.cpu.map_builder import build_map
from framework.backend.domain import CellKind

SOURCE = ROOT / "tmp" / "report"
OUT = ROOT / "docs" / "report"
FIG = OUT / "figures"
DATA = OUT / "data"

PALETTE = {
    "shortest_path": "#c0392b",
    "traffic_aware": "#e08e0b",
    "matrix_routes": "#1f6fb2",
    "fifo": "#8e8e8e",
    "road_greedy": "#2a9d8f",
    "hungarian": "#6a4c93",
}
LABEL = {
    "shortest_path": "ShortestPath (A*)",
    "traffic_aware": "TrafficAware (A* + occupancy)",
    "matrix_routes": "MatrixRoutes (ours)",
    "fifo": "FIFO",
    "road_greedy": "RoadGreedy",
    "hungarian": "Hungarian",
}
FONT = "font-family='Helvetica, Arial, sans-serif'"


def _load(name: str) -> dict[str, Any]:
    """Read one experiment JSON file from tmp/report."""
    return json.loads((SOURCE / name).read_text(encoding="utf-8"))


def _per_vehicles(report: dict[str, Any], assignment: str, planning: str) -> dict[int, dict[str, Any]]:
    """Return the per-fleet-size summary for one algorithm pair keyed by int."""
    groups = report["summary"][assignment][planning]["per_vehicles"]
    return {int(k): v for k, v in groups.items()}


def _nice_max(value: float) -> float:
    """Round an axis maximum up to 1, 2 or 5 times a power of ten."""
    if value <= 0:
        return 1.0
    exp = 10 ** math.floor(math.log10(value))
    for step in (1, 2, 5, 10):
        if value <= step * exp:
            return step * exp
    return 10 * exp


class Chart:
    """Minimal SVG line/bar chart with axes, ticks, gridlines and a legend."""

    def __init__(self, title: str, xlabel: str, ylabel: str, width: int = 560, height: int = 340) -> None:
        self.title, self.xlabel, self.ylabel = title, xlabel, ylabel
        self.w, self.h = width, height
        self.left, self.right, self.top, self.bottom = 62, 16, 36, 74
        self.parts: list[str] = []

    @property
    def pw(self) -> float:
        return self.w - self.left - self.right

    @property
    def ph(self) -> float:
        return self.h - self.top - self.bottom

    def axes(self, xticks: list[tuple[float, str]], ymax: float, yfmt: str = "{:g}", log_y: bool = False,
             ymin: float = 0.0) -> None:
        """Draw frame, y gridlines and x tick labels; store scales for later marks."""
        self.ymax, self.ymin, self.log_y = ymax, ymin, log_y
        p = self.parts
        p.append(f"<text x='{self.w/2}' y='20' text-anchor='middle' font-size='14' font-weight='600' {FONT}>{self.title}</text>")
        if log_y:
            lo, hi = math.floor(math.log10(ymin)), math.ceil(math.log10(ymax))
            ticks = [10 ** e for e in range(lo, hi + 1)]
        else:
            ticks = [ymin + (ymax - ymin) * i / 5 for i in range(6)]
        for t in ticks:
            y = self.sy(t)
            p.append(f"<line x1='{self.left}' x2='{self.w-self.right}' y1='{y:.1f}' y2='{y:.1f}' stroke='#e3e3e3'/>")
            p.append(f"<text x='{self.left-6}' y='{y+4:.1f}' text-anchor='end' font-size='11' fill='#444' {FONT}>{yfmt.format(t)}</text>")
        for x, label in xticks:
            p.append(f"<text x='{x:.1f}' y='{self.top+self.ph+16}' text-anchor='middle' font-size='11' fill='#444' {FONT}>{label}</text>")
        p.append(f"<line x1='{self.left}' x2='{self.left}' y1='{self.top}' y2='{self.top+self.ph}' stroke='#333'/>")
        p.append(f"<line x1='{self.left}' x2='{self.w-self.right}' y1='{self.top+self.ph}' y2='{self.top+self.ph}' stroke='#333'/>")
        p.append(f"<text x='{self.left+self.pw/2}' y='{self.top+self.ph+34}' text-anchor='middle' font-size='12' {FONT}>{self.xlabel}</text>")
        p.append(f"<text transform='translate(16,{self.top+self.ph/2}) rotate(-90)' text-anchor='middle' font-size='12' {FONT}>{self.ylabel}</text>")

    def sy(self, value: float) -> float:
        """Map a data value to an SVG y coordinate."""
        if self.log_y:
            lo, hi = math.log10(self.ymin), math.log10(self.ymax)
            frac = (math.log10(max(value, self.ymin)) - lo) / (hi - lo)
        else:
            frac = (value - self.ymin) / (self.ymax - self.ymin)
        return self.top + self.ph * (1 - frac)

    def line(self, points: list[tuple[float, float | None]], color: str, dash: bool = False) -> None:
        """Draw a polyline with point markers; None values break the line."""
        segment: list[str] = []
        style = " stroke-dasharray='5 4'" if dash else ""
        for x, y in points + [(0, None)]:
            if y is None:
                if len(segment) > 1:
                    self.parts.append(f"<polyline points='{' '.join(segment)}' fill='none' stroke='{color}' stroke-width='2.2'{style}/>")
                segment = []
                continue
            segment.append(f"{x:.1f},{self.sy(y):.1f}")
            self.parts.append(f"<circle cx='{x:.1f}' cy='{self.sy(y):.1f}' r='3.4' fill='{color}'/>")

    def bar(self, x: float, width: float, value: float, color: str, label: str | None = None) -> None:
        """Draw one vertical bar from the baseline, with an optional value label."""
        y = self.sy(value)
        base = self.top + self.ph
        self.parts.append(f"<rect x='{x:.1f}' y='{y:.1f}' width='{width:.1f}' height='{base-y:.1f}' fill='{color}'/>")
        if label:
            self.parts.append(f"<text x='{x+width/2:.1f}' y='{y-3:.1f}' text-anchor='middle' font-size='9.5' fill='#333' {FONT}>{label}</text>")

    def legend(self, items: list[tuple[str, str]]) -> None:
        """Draw a horizontal legend below the x-axis label."""
        x = self.left
        y = self.h - 14
        for label, color in items:
            self.parts.append(f"<rect x='{x}' y='{y-9}' width='12' height='12' fill='{color}'/>")
            self.parts.append(f"<text x='{x+16}' y='{y+1}' font-size='11' {FONT}>{label}</text>")
            x += 26 + 6.2 * len(label)

    def save(self, name: str) -> None:
        """Write the SVG file with an explicit white background."""
        body = "\n".join(self.parts)
        svg = (f"<svg xmlns='http://www.w3.org/2000/svg' width='{self.w}' height='{self.h}' "
               f"viewBox='0 0 {self.w} {self.h}'>\n<rect width='100%' height='100%' fill='white'/>\n{body}\n</svg>\n")
        (FIG / name).write_text(svg, encoding="utf-8")


def x_positions(chart: Chart, values: list[int]) -> dict[int, float]:
    """Spread categorical x values evenly across the plot width."""
    step = chart.pw / len(values)
    return {v: chart.left + step * (i + 0.5) for i, v in enumerate(values)}


def fig_layout() -> None:
    """Draw the default 29x14 warehouse with lanes, junctions, shelves and parking."""
    m = build_map(Config())
    s = 22
    w, h = m.width * s, m.height * s
    parts = [f"<rect width='100%' height='100%' fill='white'/>"]
    arrow = {(-1, 0): "←", (1, 0): "→", (0, 1): "↓", (0, -1): "↑"}
    access = {c.id for c in m.access_points}
    parking = {}
    for p in m.parking.values():
        parking[p.entry.id] = "in"
        parking[p.exit.id] = "out"
    for cell in m.cells.values():
        x, y = cell.x * s, cell.y * s
        if cell.kind == CellKind.SHELF:
            fill = "#b9a27a"
        elif cell.kind == CellKind.JUNCTION:
            fill = "#cfd8e3"
        else:
            fill = "#eef2f6"
        if cell.id in parking:
            fill = "#9bd3a8"
        parts.append(f"<rect x='{x}' y='{y}' width='{s}' height='{s}' fill='{fill}' stroke='#ffffff' stroke-width='1'/>")
        if cell.id in access:
            parts.append(f"<rect x='{x+3}' y='{y+3}' width='{s-6}' height='{s-6}' fill='none' stroke='#2a9d8f' stroke-width='1.4'/>")
        if cell.kind == CellKind.ROAD and cell.neighbors:
            n = cell.neighbors[0]
            glyph = arrow.get((n.x - cell.x, n.y - cell.y), "")
            parts.append(f"<text x='{x+s/2}' y='{y+s/2+4}' text-anchor='middle' font-size='11' fill='#55606e' {FONT}>{glyph}</text>")
    for shelf in m.shelves:
        parts.append(f"<text x='{(shelf.x+shelf.width/2)*s}' y='{(shelf.y+shelf.height/2)*s+4}' text-anchor='middle' "
                     f"font-size='11' fill='#3b2f1a' {FONT}>{shelf.id}</text>")
    legend_y = h + 18
    items = [("#eef2f6", "one-way road"), ("#cfd8e3", "junction"), ("#b9a27a", "shelf (blocked)"),
             ("#9bd3a8", "parking entry/exit"), ("none", "access point")]
    x = 4
    for color, label in items:
        stroke = "#2a9d8f" if color == "none" else "#888"
        parts.append(f"<rect x='{x}' y='{legend_y-10}' width='12' height='12' fill='{color}' stroke='{stroke}'/>")
        parts.append(f"<text x='{x+16}' y='{legend_y}' font-size='11' {FONT}>{label}</text>")
        x += 26 + 5.4 * len(label)
    svg = (f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h+30}' viewBox='0 0 {w} {h+30}'>\n"
           + "\n".join(parts) + "\n</svg>\n")
    (FIG / "layout.svg").write_text(svg, encoding="utf-8")


def fig_planners(report: dict[str, Any]) -> dict[str, Any]:
    """Pass rate, makespan, completed tasks and congestion versus fleet size."""
    planners = ["shortest_path", "traffic_aware", "matrix_routes"]
    data = {p: _per_vehicles(report, "road_greedy", p) for p in planners}
    fleets = sorted(next(iter(data.values())))
    compact = {
        p: {
            v: {
                "pass": f"{g['finished']}/{g['runs']}",
                "mean_completed": round(g["mean_completed"], 1),
                "median_finished_tick": g["median_finished_tick"],
                "congestion_pct": round(100 * g["congestion_rate"], 2),
                "utilization_pct": round(100 * g["utilization_rate"], 2),
                "fleet_wait_pct": round(100 * g["fleet_wait_rate"], 1),
                "median_sim_seconds": round(g["median_sim_seconds"], 2),
            }
            for v, g in data[p].items()
        }
        for p in planners
    }
    legend = [(LABEL[p], PALETTE[p]) for p in planners]

    c = Chart("Tasks completed within 4000 ticks (of 1000)", "fleet size (vehicles)", "mean tasks completed")
    xs = x_positions(c, fleets)
    c.axes([(xs[v], str(v)) for v in fleets], 1000)
    for p in planners:
        c.line([(xs[v], data[p][v]["mean_completed"]) for v in fleets], PALETTE[p])
    c.legend(legend)
    c.save("planners_completed.svg")

    c = Chart("Makespan of finished runs", "fleet size (vehicles)", "median ticks to finish")
    xs = x_positions(c, fleets)
    c.axes([(xs[v], str(v)) for v in fleets], 1800)
    for p in planners:
        c.line([(xs[v], data[p][v]["median_finished_tick"]) for v in fleets], PALETTE[p])
    c.legend(legend)
    c.save("planners_makespan.svg")

    c = Chart("Road congestion (blocked road-direction ticks)", "fleet size (vehicles)", "congestion rate (%)")
    xs = x_positions(c, fleets)
    c.axes([(xs[v], str(v)) for v in fleets], 40)
    for p in planners:
        c.line([(xs[v], 100 * data[p][v]["congestion_rate"]) for v in fleets], PALETTE[p])
    c.legend(legend)
    c.save("planners_congestion.svg")
    return compact


def fig_assignment(report: dict[str, Any]) -> dict[str, Any]:
    """Grouped bars of makespan per assignment algorithm and fleet size."""
    algs = ["fifo", "road_greedy", "hungarian"]
    planners = ["shortest_path", "matrix_routes"]
    compact: dict[str, Any] = {}
    for planning in planners:
        compact[planning] = {}
        for a in algs:
            groups = _per_vehicles(report, a, planning)
            compact[planning][a] = {
                v: {
                    "pass": f"{g['finished']}/{g['runs']}",
                    "mean_completed": round(g["mean_completed"], 1),
                    "median_tick": g["median_tick"],
                    "fleet_wait_pct": round(100 * g["fleet_wait_rate"], 1),
                    "median_sim_seconds": round(g["median_sim_seconds"], 2),
                }
                for v, g in groups.items()
            }
    groups_mr = {a: _per_vehicles(report, a, "matrix_routes") for a in algs}
    fleets = sorted(groups_mr["fifo"])
    c = Chart("Throughput by assignment rule (MatrixRoutes planner)", "fleet size (vehicles)",
              "tasks completed per 100 ticks")
    xs = x_positions(c, fleets)
    c.axes([(xs[v], str(v)) for v in fleets], 120)
    width = c.pw / len(fleets) / (len(algs) + 1)
    for v in fleets:
        for i, a in enumerate(algs):
            g = groups_mr[a][v]
            # Throughput: tasks per 100 ticks over the actual run length.
            value = 100 * g["mean_completed"] / g["median_tick"]
            c.bar(xs[v] - width * len(algs) / 2 + i * width, width * 0.92, value, PALETTE[a], f"{value:.0f}")
    c.legend([(LABEL[a], PALETTE[a]) for a in algs])
    c.save("assignment_throughput.svg")
    return compact


def fig_scaling(report: dict[str, Any]) -> dict[str, Any]:
    """Matching quality gap and call time versus size; planner time per tick."""
    algs = ["fifo", "road_greedy", "hungarian"]
    rows = report["assignment_dispersed"]
    compact = {"assignment_dispersed": [], "assignment_parked": [], "planning": []}
    for r in rows:
        compact["assignment_dispersed"].append({k: (round(v, 3) if isinstance(v, float) else v)
                                                for k, v in r.items() if k != "samples_ms"})
    for r in report["assignment_scaling"]:
        compact["assignment_parked"].append({k: (round(v, 3) if isinstance(v, float) else v)
                                             for k, v in r.items() if k != "samples_ms"})
    for r in report["planning_scaling"]:
        compact["planning"].append({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})

    def table(balanced: bool) -> dict[str, dict[int, dict[str, Any]]]:
        out: dict[str, dict[int, dict[str, Any]]] = {a: {} for a in algs}
        for r in rows:
            if (r["vehicles"] == r["tasks"]) == balanced:
                out[r["assignment"]][r["vehicles"]] = r
        return out

    # FIFO's gap is an order of magnitude larger, so plot it as a ratio on its own
    # chart and plot RoadGreedy's much smaller gap in percent on a second chart.
    gaps = {}
    for balanced in (True, False):
        t = table(balanced)
        fleets = sorted(t["hungarian"])
        gaps[balanced] = {
            a: {v: t[a][v]["mean_pickup_cost"] / t["hungarian"][v]["mean_pickup_cost"] for v in fleets} for a in algs
        }
    fleets = sorted(gaps[True]["hungarian"])
    c = Chart("FIFO pickup distance relative to optimum", "vehicles V (dispersed starts)", "FIFO cost / Hungarian cost")
    xs = x_positions(c, fleets)
    c.axes([(xs[v], str(v)) for v in fleets], 20, "{:.0f}x")
    styles = {True: ("tasks = vehicles", "#8e8e8e"), False: ("tasks = 6.25 x vehicles", "#3d3d3d")}
    for balanced, (label, color) in styles.items():
        c.line([(xs[v], gaps[balanced]["fifo"][v]) for v in fleets], color, dash=balanced)
    c.legend([(label, color) for label, color in styles.values()])
    c.save("assignment_gap_fifo.svg")

    c = Chart("RoadGreedy pickup distance above optimum", "vehicles V (dispersed starts)", "extra distance vs. Hungarian (%)")
    xs = x_positions(c, fleets)
    c.axes([(xs[v], str(v)) for v in fleets], 15, "{:.0f}%")
    styles = {True: ("tasks = vehicles", "#2a9d8f"), False: ("tasks = 6.25 x vehicles", "#0b5a52")}
    for balanced, (label, color) in styles.items():
        c.line([(xs[v], 100 * (gaps[balanced]["road_greedy"][v] - 1)) for v in fleets], color, dash=not balanced)
    c.legend([(label, color) for label, color in styles.values()])
    c.save("assignment_gap_greedy.svg")

    t = table(True)
    fleets = sorted(t["hungarian"])
    c = Chart("Assignment call time, tasks = vehicles (log scale)", "vehicles V (dispersed starts)", "milliseconds per assign()")
    xs = x_positions(c, fleets)
    c.axes([(xs[v], str(v)) for v in fleets], 1000, "{:g}", log_y=True, ymin=0.001)
    for a in algs:
        c.line([(xs[v], max(t[a][v]["median_ms"], 0.001)) for v in fleets], PALETTE[a])
    c.legend([(LABEL[a], PALETTE[a]) for a in algs])
    c.save("assignment_time.svg")

    planners = ["shortest_path", "traffic_aware", "matrix_routes"]
    prow = {p: {r["vehicles"]: r for r in report["planning_scaling"] if r["planning"] == p} for p in planners}
    fleets = sorted(prow["shortest_path"])
    c = Chart("Planner cost per tick (first 400 ticks)", "fleet size (vehicles)", "milliseconds in update() per tick")
    xs = x_positions(c, fleets)
    c.axes([(xs[v], str(v)) for v in fleets], _nice_max(max(r["update_ms_per_tick"] for p in planners for r in prow[p].values())), "{:.1f}")
    for p in planners:
        c.line([(xs[v], prow[p][v]["update_ms_per_tick"]) for v in fleets], PALETTE[p])
    c.legend([(LABEL[p], PALETTE[p]) for p in planners])
    c.save("planner_time.svg")
    return compact


def fig_ablation(planners: dict[str, Any]) -> dict[str, Any]:
    """MatrixRoutes ablation and occupancy-weight sweep at 60/80/100 vehicles."""
    variants: dict[str, dict[int, dict[str, Any]]] = {}
    variants["ShortestPath (no diagnosis)"] = _per_vehicles(planners, "road_greedy", "shortest_path")
    variants["MR, 1 candidate (diagnosis only)"] = _per_vehicles(_load("ablation_k1.json"), "road_greedy", "matrix_routes")
    variants["MR default (w=0.25)"] = _per_vehicles(planners, "road_greedy", "matrix_routes")
    for w in ("0.5", "1", "4", "8"):
        path = SOURCE / f"sweep_w{w}.json"
        if path.exists():
            variants[f"MR w={w}"] = _per_vehicles(_load(path.name), "road_greedy", "matrix_routes")
    compact = {
        name: {
            v: {
                "pass": f"{g['finished']}/{g['runs']}",
                "mean_completed": round(g["mean_completed"], 1),
                "median_finished_tick": g["median_finished_tick"],
                "congestion_pct": round(100 * g["congestion_rate"], 2),
                "median_sim_seconds": round(g["median_sim_seconds"], 2),
            }
            for v, g in groups.items() if v in (60, 80, 100)
        }
        for name, groups in variants.items()
    }
    weights = [("0.25", "MR default (w=0.25)")] + [(w, f"MR w={w}") for w in ("0.5", "1", "4", "8")]
    weights = [(w, k) for w, k in weights if k in variants]
    fleets = [60, 80, 100]
    colors = {60: "#9ecae1", 80: "#4292c6", 100: "#08519c"}
    c = Chart("MatrixRoutes: occupancy weight vs. makespan", "occupancy_weight (distance_weight = 1)", "median ticks to finish")
    xs = {w: c.left + c.pw / len(weights) * (i + 0.5) for i, (w, _) in enumerate(weights)}
    c.ymin = 0
    c.axes([(xs[w], w) for w, _ in weights], 800)
    width = c.pw / len(weights) / 4
    for w, key in weights:
        for i, v in enumerate(fleets):
            value = variants[key][v]["median_finished_tick"]
            c.bar(xs[w] - 1.5 * width + i * width, width * 0.92, value, colors[v], f"{value:.0f}")
    c.legend([(f"{v} vehicles", colors[v]) for v in fleets])
    c.save("ablation_weight.svg")
    return compact


def main() -> int:
    """Build every figure and compact data file used by the report."""
    FIG.mkdir(parents=True, exist_ok=True)
    DATA.mkdir(parents=True, exist_ok=True)
    planners = _load("planners.json")
    outputs = {
        "planners.json": fig_planners(planners),
        "assignment.json": fig_assignment(_load("assignment.json")),
        "scaling.json": fig_scaling(_load("scaling.json")),
        "ablation.json": fig_ablation(planners),
    }
    fig_layout()
    meta = {k: planners[k] for k in ("python", "platform", "requested_ticks", "tasks") if k in planners}
    for name, payload in outputs.items():
        (DATA / name).write_text(json.dumps({"environment": meta, "summary": payload}, indent=1), encoding="utf-8")
    print(f"figures: {sorted(p.name for p in FIG.glob('*.svg'))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
