# Diagram input and visual rules

`build_overview.py` reads UTF-8 JSON. Coordinates are SVG units. The example below is deliberately generic; replace every business fact with the user's source material.

```json
{
  "title": "项目跨系统协同总图",
  "subtitle": "一个项目从合同到成果交付的系统接力",
  "canvas": {"width": 1500, "height": 750},
  "lanes": [
    {"id": "entry", "title": "业务入口", "systems": "经营系统", "y": 125, "height": 170, "color": "gray"},
    {"id": "core", "title": "项目管理", "systems": "项目系统", "y": 315, "height": 175, "color": "blue"},
    {"id": "support", "title": "资源支撑", "systems": "人力系统", "y": 510, "height": 170, "color": "amber"}
  ],
  "nodes": [
    {"id": "contract", "lane": "entry", "x": 205, "code": "经营", "title": "确认合同", "detail": "形成合同资料"},
    {"id": "project", "lane": "core", "x": 525, "code": "项目", "title": "项目立项", "detail": "形成项目记录"},
    {"id": "task", "lane": "core", "x": 875, "code": "项目", "title": "分派任务", "detail": "形成个人任务"},
    {"id": "staff", "lane": "support", "x": 875, "code": "人力", "title": "人员信息", "detail": "岗位与在岗情况"}
  ],
  "edges": [
    {"from": "contract", "to": "project", "kind": "main", "label": "合同信息"},
    {"from": "project", "to": "task", "kind": "main", "label": "项目任务"},
    {"from": "staff", "to": "task", "kind": "support", "label": "可用人员", "from_anchor": "top", "to_anchor": "bottom", "via": [[990, 495]]}
  ]
}
```

## Fields

- `canvas.width` and `canvas.height`: drawing extent. Keep the drawing compact enough to read at fit-to-screen; pan remains available for dense maps.
- `lanes`: responsibility groups in top-to-bottom order. `y` and `height` must not overlap. `color` accepts `gray`, `blue`, `purple`, `green`, `amber`, or `teal`; custom `fill` and `label_fill` can override the palette.
- `nodes`: unique `id`, valid `lane`, left coordinate `x`, `code`, `title`, and optional `detail`. Defaults are 230 × 130; override with `width`, `height`, or `y` when needed. Optional `status` shows a small badge; `href` makes a node open an existing relative page.
- `edges`: `from`, `to`, optional `kind` (`main`, `support`, `data`, `feedback`), and a short `label` naming the item or result passed. `main` is solid blue, `support` dashed amber, `data` solid teal, and `feedback` dashed purple.
- Optional `bands`: horizontal aggregate or shared-view bars: `x`, `y`, `width`, `height`, `title`, and optional `color`. Use a band only when it is a genuine cross-cutting view, not to disguise a missing process step.

## Routing

The generator chooses a simple orthogonal route between boxes. For a route that would cross a node, specify `from_anchor` and `to_anchor` (`left`, `right`, `top`, `bottom`) plus intermediate `via` points. Each pair of consecutive points must share an x or y coordinate. `label_at: [x, y]` overrides the label position. Leave a visible straight segment before the arrowhead; the generator rejects endpoints with less than 14 units of approach.

Put the main path in a visually continuous left-to-right chain. A supporting lane should point to the business node it supports; do not imply the entire lane executes before the main chain. When a result returns to an earlier system, label the return and route it outside busy node rows. For uncertain integration, use wording such as “参考××信息；获取方式待核对” in `detail` or a diagram note, rather than asserting automatic synchronization.
