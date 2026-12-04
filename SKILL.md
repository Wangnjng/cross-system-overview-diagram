---
name: cross-system-overview-diagram
description: Create or revise a single-file HTML/SVG overview of a business chain across multiple systems, using system swimlanes and labeled main, support, data, and feedback links. Use for enterprise or project-level 综合总图, not 岗位级步骤图.
---

# Cross-system overview diagram

Make an overview that lets a reader trace one business object from its source through responsible systems to its final result, while seeing which systems supply resources or receive data. The visual approach is derived from the “综合总图” in the user's V11.15 enterprise flow overview; its S01-specific facts are examples, not defaults.

## Business model before drawing

- Pick the diagram's scope and the object being followed (for example, one project, one order, or one case). Separate that main chain from organization-wide capabilities that merely support it.
- For each main node, record the responsible system, business action, and output handed to the next node. Label arrows with the actual handoff item or decision result, not just “对接”.
- Draw resource inputs, shared data, and return paths as distinct link types. A reference to another system does not by itself prove an automatic interface or an additional human step.
- Preserve parallel work and loops. Mark tentative ownership, rules, or implementation status as “待核对” or “演示”; do not promote them into confirmed main steps.
- Keep node text at overview level. Put detailed岗位动作 in a drill-down only when the user needs them.

## Build

Use [references/spec.md](references/spec.md) for the JSON format and routing guidance. For a new standalone diagram, fill a diagram-specific JSON spec and run the script from this skill folder:

```text
python scripts/build_overview.py input.json output.html [--svg output.svg]
```

The script creates an offline single-file page with SVG lanes, compact nodes, semantic arrows, drag-to-pan, wheel zoom, and fit on open. It has no external assets. Use the output location and navigation behavior requested by the user. Relative node links are optional and should point only to deliverables that actually exist.

When revising an existing page, preserve its navigation and surrounding content unless the user asks to change them; apply this diagram language to the requested chart rather than replacing the whole page with the generator output.

The default layout language is: main chain left to right; supporting systems in separate lanes below or alongside it; shared data foundation at the bottom when relevant. Choose the number and order of lanes from the business, not from the V11.15 example. Place nodes to reduce crossings and unused space; use explicit orthogonal waypoints for complex returns.

## Review

Check the rendered page at the intended screen size: all node text is readable, arrows enter boxes with a visible final segment, labels do not hide nodes, links work, and drag does not select text. Walk every main edge and every support/data return against the source material. Validate the JSON and regenerate after edits; keep the source JSON beside the HTML when the user may revise the diagram.
