#!/usr/bin/env python3
"""Build a compact, offline cross-system overview from a JSON specification."""

from __future__ import annotations

import argparse
import html
import json
import re
import unicodedata
from pathlib import Path


PALETTE = {
    "gray": ("#EDF3F7", "#D9E4EC", "#71879A"),
    "blue": ("#E8F3FB", "#CFE6F7", "#2F75B5"),
    "purple": ("#F1ECF6", "#DED2EB", "#8063A6"),
    "green": ("#EAF4E7", "#D5E8D1", "#5A9A55"),
    "amber": ("#FFF3E2", "#FFE4B9", "#C9871B"),
    "teal": ("#E8F5F3", "#CFE8E4", "#2B8079"),
}
EDGE_STYLES = {
    "main": ("#2D6F9F", "arrow-main", ""),
    "support": ("#C9871B", "arrow-support", "6 5"),
    "data": ("#2B8079", "arrow-data", ""),
    "feedback": ("#8063A6", "arrow-feedback", "6 5"),
}
ANCHORS = {"left", "right", "top", "bottom"}


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def svg_tag(name: str, attrs: dict[str, object], body: str = "") -> str:
    rendered = " ".join(f'{key.replace("_", "-")}="{esc(value)}"' for key, value in attrs.items())
    return f"<{name} {rendered}>{body}</{name}>"


def color(value: object, fallback: str) -> str:
    if value is None:
        return fallback
    if not isinstance(value, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        raise ValueError(f"Color must be #RRGGBB: {value!r}")
    return value


def number(value: object, label: str) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ValueError(f"{label} must be a number")
    return float(value)


def fmt(value: float) -> str:
    return f"{value:g}"


def glyph_units(char: str) -> float:
    return 1.0 if unicodedata.east_asian_width(char) in {"F", "W"} else 0.55


def wrap_text(value: object, max_units: float, max_lines: int, label: str) -> list[str]:
    result: list[str] = []
    for paragraph in str(value).replace("|", "\n").splitlines() or [""]:
        line = ""
        used = 0.0
        for char in paragraph:
            width = glyph_units(char)
            if line and used + width > max_units:
                result.append(line.strip())
                line, used = "", 0.0
            line += char
            used += width
        result.append(line.strip())
    if len(result) > max_lines:
        raise ValueError(f"{label} needs {len(result)} lines; shorten it or widen its box")
    return result


def text_lines(x: float, y: float, rows: list[str], size: int, weight: int,
               fill: str, gap: int, anchor: str = "middle") -> str:
    children = "".join(svg_tag("tspan", {"x": fmt(x), "dy": 0 if i == 0 else gap}, esc(row))
                       for i, row in enumerate(rows))
    return svg_tag("text", {"x": fmt(x), "y": fmt(y), "fill": fill,
                             "font_size": size, "font_weight": weight,
                             "text_anchor": anchor}, children)


def rect(x: float, y: float, width: float, height: float, fill: str,
         stroke: str = "none", radius: int = 12, stroke_width: int = 1) -> str:
    return svg_tag("rect", {"x": fmt(x), "y": fmt(y), "width": fmt(width),
                             "height": fmt(height), "rx": radius, "fill": fill,
                             "stroke": stroke, "stroke_width": stroke_width})


def validate_and_layout(spec: dict) -> tuple[float, float, list[dict], dict[str, dict]]:
    canvas = spec.get("canvas") or {}
    width = number(canvas.get("width"), "canvas.width")
    height = number(canvas.get("height"), "canvas.height")
    if width < 600 or height < 400:
        raise ValueError("Canvas must be at least 600 × 400")
    lanes = spec.get("lanes")
    if not isinstance(lanes, list) or not lanes:
        raise ValueError("lanes must be a nonempty list")
    lane_by_id: dict[str, dict] = {}
    for raw in lanes:
        lane = dict(raw)
        lane_id = lane.get("id")
        if not isinstance(lane_id, str) or not lane_id or lane_id in lane_by_id:
            raise ValueError(f"Invalid or duplicate lane id: {lane_id!r}")
        lane["y"] = number(lane.get("y"), f"lane {lane_id}.y")
        lane["height"] = number(lane.get("height"), f"lane {lane_id}.height")
        if lane["y"] < 100 or lane["height"] < 100 or lane["y"] + lane["height"] > height:
            raise ValueError(f"Lane {lane_id} is outside the canvas or too short")
        if lane.get("color", "blue") not in PALETTE:
            raise ValueError(f"Unknown lane color: {lane.get('color')!r}")
        lane_by_id[lane_id] = lane
    ordered = sorted(lane_by_id.values(), key=lambda lane: lane["y"])
    for before, after in zip(ordered, ordered[1:]):
        if before["y"] + before["height"] > after["y"]:
            raise ValueError(f"Lanes {before['id']} and {after['id']} overlap")

    raw_nodes = spec.get("nodes")
    if not isinstance(raw_nodes, list) or not raw_nodes:
        raise ValueError("nodes must be a nonempty list")
    nodes: dict[str, dict] = {}
    for raw in raw_nodes:
        node = dict(raw)
        node_id = node.get("id")
        if not isinstance(node_id, str) or not node_id or node_id in nodes:
            raise ValueError(f"Invalid or duplicate node id: {node_id!r}")
        lane_id = node.get("lane")
        if lane_id not in lane_by_id:
            raise ValueError(f"Node {node_id} has unknown lane {lane_id!r}")
        lane = lane_by_id[lane_id]
        node["x"] = number(node.get("x"), f"node {node_id}.x")
        node["width"] = number(node.get("width", 230), f"node {node_id}.width")
        node["height"] = number(node.get("height", 130), f"node {node_id}.height")
        node["y"] = number(node.get("y", lane["y"] + (lane["height"] - node["height"]) / 2),
                           f"node {node_id}.y")
        if node["width"] < 150 or node["height"] < 115:
            raise ValueError(f"Node {node_id} is too small for readable labels")
        if node["x"] < 185 or node["x"] + node["width"] > width - 20:
            raise ValueError(f"Node {node_id} is outside the usable horizontal canvas")
        if node["y"] < lane["y"] + 8 or node["y"] + node["height"] > lane["y"] + lane["height"] - 8:
            raise ValueError(f"Node {node_id} does not fit inside lane {lane_id}")
        for field in ("code", "title"):
            if not isinstance(node.get(field), str) or not node[field].strip():
                raise ValueError(f"Node {node_id} needs {field}")
        if "href" in node and (not isinstance(node["href"], str)
                               or re.match(r"(?i)\s*(?:javascript|data):", node["href"])):
            raise ValueError(f"Node {node_id} has an unsafe href")
        node["lane_info"] = lane
        nodes[node_id] = node
    values = list(nodes.values())
    for i, a in enumerate(values):
        for b in values[i + 1:]:
            if a["lane"] == b["lane"] and a["x"] < b["x"] + b["width"] and b["x"] < a["x"] + a["width"] and a["y"] < b["y"] + b["height"] and b["y"] < a["y"] + a["height"]:
                raise ValueError(f"Nodes {a['id']} and {b['id']} overlap")
    return width, height, ordered, nodes


def anchor_point(node: dict, side: str) -> tuple[float, float]:
    x, y, w, h = (node[key] for key in ("x", "y", "width", "height"))
    return {"left": (x, y + h / 2), "right": (x + w, y + h / 2),
            "top": (x + w / 2, y), "bottom": (x + w / 2, y + h)}[side]


def route(edge: dict, nodes: dict[str, dict], canvas_height: float) -> tuple[str, tuple[float, float]]:
    source, target = nodes[edge["from"]], nodes[edge["to"]]
    if "from_anchor" in edge or "to_anchor" in edge:
        from_side = edge.get("from_anchor", "right")
        to_side = edge.get("to_anchor", "left")
    elif target["x"] >= source["x"] + source["width"] + 14:
        from_side, to_side = "right", "left"
    elif target["x"] < source["x"]:
        from_side, to_side = "bottom", "bottom"
    elif target["y"] > source["y"] + source["height"]:
        from_side, to_side = "bottom", "top"
    else:
        from_side, to_side = "top", "bottom"
    if from_side not in ANCHORS or to_side not in ANCHORS:
        raise ValueError("Edge anchors must be left, right, top, or bottom")
    start, end = anchor_point(source, from_side), anchor_point(target, to_side)
    if "via" in edge:
        via = edge["via"]
        if not isinstance(via, list):
            raise ValueError("edge.via must be a list of [x,y] pairs")
        middle = []
        for i, point in enumerate(via):
            if not isinstance(point, list) or len(point) != 2:
                raise ValueError(f"edge.via[{i}] must be [x,y]")
            middle.append((number(point[0], "via.x"), number(point[1], "via.y")))
        points = [start, *middle, end]
    elif start[0] == end[0] or start[1] == end[1]:
        points = [start, end]
    elif from_side == "bottom" and to_side == "bottom":
        bypass_y = min(canvas_height - 18, max(start[1], end[1]) + 30)
        points = [start, (start[0], bypass_y), (end[0], bypass_y), end]
    elif from_side in {"top", "bottom"} and to_side in {"top", "bottom"}:
        middle_y = (start[1] + end[1]) / 2
        points = [start, (start[0], middle_y), (end[0], middle_y), end]
    else:
        middle_x = (start[0] + end[0]) / 2
        points = [start, (middle_x, start[1]), (middle_x, end[1]), end]
    points = [point for i, point in enumerate(points) if i == 0 or point != points[i - 1]]
    for a, b in zip(points, points[1:]):
        if a[0] != b[0] and a[1] != b[1]:
            raise ValueError(f"Edge {edge['from']} → {edge['to']} needs orthogonal waypoints")
    if len(points) < 2 or abs(points[-1][0] - points[-2][0]) + abs(points[-1][1] - points[-2][1]) < 14:
        raise ValueError(f"Edge {edge['from']} → {edge['to']} approaches the target too closely")
    path = "M" + " L".join(f"{fmt(x)} {fmt(y)}" for x, y in points)
    if "label_at" in edge:
        value = edge["label_at"]
        if not isinstance(value, list) or len(value) != 2:
            raise ValueError("edge.label_at must be [x,y]")
        label_at = (number(value[0], "label_at.x"), number(value[1], "label_at.y"))
    else:
        horizontal = [(a, b) for a, b in zip(points, points[1:]) if a[1] == b[1]]
        if horizontal:
            a, b = max(horizontal, key=lambda pair: abs(pair[1][0] - pair[0][0]))
            label_at = ((a[0] + b[0]) / 2, a[1] - 9)
        else:
            a, b = points[0], points[-1]
            label_at = (a[0] + 10, (a[1] + b[1]) / 2)
    return path, label_at


def build_svg(spec: dict) -> str:
    width, height, lanes, nodes = validate_and_layout(spec)
    if not isinstance(spec.get("title"), str) or not spec["title"].strip():
        raise ValueError("title is required")
    parts: list[str] = []
    marker_defs = "".join(
        svg_tag("marker", {"id": marker, "viewBox": "0 0 10 10", "refX": 9,
                             "refY": 5, "markerWidth": 6, "markerHeight": 6,
                             "orient": "auto"},
                svg_tag("path", {"d": "M0 0L10 5L0 10z", "fill": stroke}))
        for stroke, marker, _ in EDGE_STYLES.values()
    )
    parts.append(svg_tag("defs", {}, marker_defs))
    parts.append(rect(0, 0, width, height, "#F8FBFE", radius=0))
    parts.append(text_lines(32, 50, [spec["title"]], 31, 800, "#173B64", 0, "start"))
    if spec.get("subtitle"):
        parts.append(text_lines(32, 78, [str(spec["subtitle"])], 15, 400, "#60758A", 0, "start"))
    for lane in lanes:
        fill, label_fill, _ = PALETTE[lane.get("color", "blue")]
        fill = color(lane.get("fill"), fill)
        label_fill = color(lane.get("label_fill"), label_fill)
        y, lane_h = lane["y"], lane["height"]
        parts.append(rect(20, y, width - 40, lane_h, fill, "#D3E0EA", 13, 1))
        parts.append(rect(20, y, 150, lane_h, label_fill, radius=13))
        title = wrap_text(lane.get("title", lane["id"]), 6.5, 2, f"lane {lane['id']} title")
        systems = wrap_text(lane.get("systems", ""), 11, 2, f"lane {lane['id']} systems")
        first_y = y + lane_h / 2 - (len(title) - 1) * 9 - (18 if systems != [""] else 0)
        parts.append(text_lines(95, first_y, title, 17, 800, "#244965", 21))
        if systems != [""]:
            parts.append(text_lines(95, first_y + len(title) * 22, systems, 12, 600, "#526B80", 17))

    for band in spec.get("bands", []):
        for key in ("x", "y", "width", "height", "title"):
            if key not in band:
                raise ValueError(f"Band needs {key}")
        x, y, w, h = (number(band[key], f"band.{key}") for key in ("x", "y", "width", "height"))
        parts.append(rect(x, y, w, h, color(band.get("color"), "#DCECF8"), "#78A9CC", 9, 1))
        parts.append(text_lines(x + w / 2, y + h / 2 + 5, [str(band["title"])],
                                15, 700, "#276995", 0))

    edge_parts: list[str] = []
    label_parts: list[str] = []
    for edge in spec.get("edges", []):
        if edge.get("from") not in nodes or edge.get("to") not in nodes:
            raise ValueError(f"Edge has unknown node: {edge!r}")
        kind = edge.get("kind", "main")
        if kind not in EDGE_STYLES:
            raise ValueError(f"Unknown edge kind: {kind!r}")
        stroke, marker, dash = EDGE_STYLES[kind]
        path, label_at = route(edge, nodes, height)
        attrs: dict[str, object] = {"d": path, "fill": "none", "stroke": stroke,
                                    "stroke_width": 2.4, "stroke_linecap": "round",
                                    "stroke_linejoin": "round", "marker_end": f"url(#{marker})"}
        if dash:
            attrs["stroke_dasharray"] = dash
        edge_parts.append(svg_tag("path", attrs))
        if edge.get("label"):
            label_parts.append(text_lines(label_at[0], label_at[1], [str(edge["label"])],
                                          12, 700, stroke, 0))
    parts.extend(edge_parts)

    for node in nodes.values():
        x, y, w, h = (node[key] for key in ("x", "y", "width", "height"))
        _, _, stroke = PALETTE[node["lane_info"].get("color", "blue")]
        stroke = color(node.get("stroke"), stroke)
        group = [svg_tag("title", {}, esc(node.get("detail") or node["title"])),
                 rect(x, y, w, h, "#FFFFFF", stroke, 12, 2)]
        group.append(text_lines(x + 14, y + 23, [node["code"]], 13, 800, stroke, 0, "start"))
        title_rows = wrap_text(node["title"], (w - 26) / 19, 2, f"node {node['id']} title")
        group.append(text_lines(x + w / 2, y + 53, title_rows, 19, 800, "#173B60", 22))
        if node.get("detail"):
            detail_rows = wrap_text(node["detail"], (w - 26) / 12, 2, f"node {node['id']} detail")
            detail_y = y + (101 if len(title_rows) == 2 else 91)
            if detail_y + (len(detail_rows) - 1) * 17 > y + h - 8:
                raise ValueError(f"Node {node['id']} needs more height for its detail")
            group.append(text_lines(x + w / 2, detail_y, detail_rows, 12, 500, "#536B80", 17))
        if node.get("status"):
            status = str(node["status"])
            if len(status) > 5:
                raise ValueError(f"Node {node['id']} status is too long")
            group.append(rect(x + w - 67, y + 9, 55, 22, "#EEEAF5", radius=8))
            group.append(text_lines(x + w - 39, y + 25, [status], 11, 700, "#735895", 0))
        node_svg = svg_tag("g", {"class": "node", "data_id": node["id"]}, "".join(group))
        if node.get("href"):
            node_svg = svg_tag("a", {"href": node["href"]}, node_svg)
        parts.append(node_svg)
    parts.extend(label_parts)
    return svg_tag("svg", {"xmlns": "http://www.w3.org/2000/svg",
                            "viewBox": f"0 0 {fmt(width)} {fmt(height)}",
                            "width": fmt(width), "height": fmt(height),
                            "role": "img", "aria_label": spec["title"]}, "".join(parts))


def build_html(spec: dict, svg: str) -> str:
    title = esc(spec["title"])
    subtitle = esc(spec.get("subtitle", ""))
    legend = "".join(f'<span class="legend-item {kind}">{label}</span>' for kind, label in
                     (("main", "主流程"), ("support", "资源支撑"),
                      ("data", "数据传递"), ("feedback", "反馈")))
    return f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>
*{{box-sizing:border-box}}html,body{{margin:0;width:100%;height:100%;font-family:"Microsoft YaHei","PingFang SC",system-ui,sans-serif;color:#20364d}}
body{{display:grid;grid-template-rows:auto 1fr;background:#edf3f8;overflow:hidden}}
header{{background:linear-gradient(120deg,#15375e,#225f91);color:#fff;padding:13px 19px;display:flex;align-items:center;justify-content:space-between;gap:18px;flex-wrap:wrap;box-shadow:0 3px 14px #173b6033}}
h1{{font-size:21px;line-height:1.25;margin:0}}header p{{font-size:12px;margin:4px 0 0;color:#d7e7f6}}
.legend{{display:flex;gap:14px;flex-wrap:wrap;font-size:12px}}.legend-item{{white-space:nowrap;display:inline-flex;align-items:center;gap:6px}}.legend-item::before{{content:"";display:inline-block;width:22px;border-top:3px solid}}
.legend-item.main::before{{border-color:#2D6F9F}}.legend-item.support::before{{border-color:#C9871B;border-top-style:dashed}}.legend-item.data::before{{border-color:#2B8079}}.legend-item.feedback::before{{border-color:#8063A6;border-top-style:dashed}}
#viewport{{position:relative;overflow:hidden;min-height:0;cursor:grab;touch-action:none;background-color:#eaf1f7;background-image:linear-gradient(#3f698f12 1px,transparent 1px),linear-gradient(90deg,#3f698f12 1px,transparent 1px);background-size:24px 24px;user-select:none;-webkit-user-select:none}}
#viewport.dragging{{cursor:grabbing}}#stage{{position:absolute;left:0;top:0;transform-origin:0 0;will-change:transform;filter:drop-shadow(0 8px 22px #1b3e5d25)}}svg{{display:block;background:#fff}}svg text{{font-family:"Microsoft YaHei","PingFang SC",system-ui,sans-serif}}svg .node{{cursor:default}}svg a .node{{cursor:pointer}}svg a:hover rect{{filter:brightness(.96)}}
.hint{{position:absolute;right:12px;bottom:10px;background:#173b60e6;color:#fff;border-radius:8px;padding:7px 10px;font-size:11px;pointer-events:none}}@media print{{header,.hint{{display:none}}body{{display:block}}#viewport{{overflow:visible}}#stage{{position:static!important;transform:none!important}}}}
</style></head><body><header><div><h1>{title}</h1><p>{subtitle}</p></div><div class="legend">{legend}</div></header>
<main id="viewport" aria-label="可拖动的跨系统流程图"><div id="stage">{svg}</div><div class="hint">拖动查看 · 滚轮缩放 · 双击适合屏幕</div></main>
<script>
(function(){{
 const viewport=document.getElementById('viewport'),stage=document.getElementById('stage'),svg=stage.querySelector('svg');
 const bounds=svg.viewBox.baseVal;let scale=1,x=0,y=0,fitMode=true,down=null,moved=false;
 function render(){{stage.style.transform=`translate(${{x}}px,${{y}}px) scale(${{scale}})`}}
 function fit(){{const pad=24;scale=Math.min((viewport.clientWidth-pad*2)/bounds.width,(viewport.clientHeight-pad*2)/bounds.height);scale=Math.max(.05,Math.min(3,scale));x=(viewport.clientWidth-bounds.width*scale)/2;y=(viewport.clientHeight-bounds.height*scale)/2;fitMode=true;render()}}
 function zoom(next,cx,cy){{next=Math.max(.05,Math.min(4,next));const wx=(cx-x)/scale,wy=(cy-y)/scale;x=cx-wx*next;y=cy-wy*next;scale=next;fitMode=false;render()}}
 viewport.addEventListener('pointerdown',e=>{{if(e.button!==0)return;down={{id:e.pointerId,x:e.clientX,y:e.clientY}};moved=false;viewport.setPointerCapture(e.pointerId)}});
 viewport.addEventListener('pointermove',e=>{{if(!down||e.pointerId!==down.id)return;const dx=e.clientX-down.x,dy=e.clientY-down.y;if(Math.abs(dx)+Math.abs(dy)>3)moved=true;if(!moved)return;e.preventDefault();x+=dx;y+=dy;down.x=e.clientX;down.y=e.clientY;fitMode=false;viewport.classList.add('dragging');render()}});
 function stop(e){{if(!down)return;try{{viewport.releasePointerCapture(down.id)}}catch(_){{}}down=null;viewport.classList.remove('dragging')}}
 viewport.addEventListener('pointerup',stop);viewport.addEventListener('pointercancel',stop);
 viewport.addEventListener('click',e=>{{if(moved){{e.preventDefault();e.stopPropagation();moved=false}}}},true);
 viewport.addEventListener('wheel',e=>{{e.preventDefault();const r=viewport.getBoundingClientRect();zoom(scale*(e.deltaY<0?1.13:1/1.13),e.clientX-r.left,e.clientY-r.top)}},{{passive:false}});
 viewport.addEventListener('dblclick',fit);window.addEventListener('resize',()=>{{if(fitMode)fit()}});requestAnimationFrame(fit);
}})();
</script></body></html>
'''


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="UTF-8 JSON diagram specification")
    parser.add_argument("output", type=Path, help="standalone HTML output")
    parser.add_argument("--svg", type=Path, help="optional standalone SVG output")
    args = parser.parse_args()
    spec = json.loads(args.input.read_text(encoding="utf-8"))
    svg = build_svg(spec)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(build_html(spec, svg), encoding="utf-8")
    if args.svg:
        args.svg.parent.mkdir(parents=True, exist_ok=True)
        args.svg.write_text(svg, encoding="utf-8")


if __name__ == "__main__":
    main()
