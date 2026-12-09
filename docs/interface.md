# Publisher interface

The publisher uses the neutral dark palette from
[DCC-MCP Desktop](https://github.com/dcc-mcp/dcc-mcp-desktop), with the familiar
publishing structure of [Pyblish Lite](https://github.com/pyblish/pyblish-lite).
The primary task is to select instances, inspect checks and publish an asset.

## Palette and density

| Token | Value | Use |
| --- | --- | --- |
| `--dcc-sidebar` | `#111112` | Header, native pane and bottom controls |
| `--dcc-canvas` | `#141415` | Main workspace |
| `--dcc-card` | `#1a1a1d` | Details and task progress |
| `--dcc-divider` | `#222225` | Quiet pane boundaries |
| `--dcc-text` | `#ececef` | Primary text and publish button |
| `--dcc-muted` | `#8e8e93` | Secondary text |
| `--dcc-running` | `#3b82f6` | Running task progress |
| `--dcc-failed` | `#ef4444` | Error indicators |
| `--dcc-completed` | `#a1a1aa` | Completed checks |
| `--dcc-connected` | `#22c55e` | Small connection indicator |

Use neutral selection fills rather than tinting whole panes. Green is not a
background or an action color. Shared CSS tokens own the Web palette; native Qt
controls and the recording stage use the same neutral surfaces. Fonts remain
bundled for offline use. Body text is 12 px, pane labels 13 px, detail titles
16 px, with spacing on a 4 px grid. Native labels use point sizes for host DPI.

## Layout and behavior

- **Overview** pairs instances and plugin lists. Family headings and publish
  checkboxes stay beside each instance; plugins are grouped by Collect,
  Validate, Extract and Integrate. Compact rows replace decorative cards.
- Plugin details open on selection or through the pane toggle. They are closed
  initially. Error text, traceback, plugin Actions and optional AI share the
  existing inspector; AI stays out of the normal publishing path.
- **Terminal** reads the same real session results, including errors without
  log records and previous results after repair. Filter by plugin, instance,
  level or text; selecting a plugin returns to its inspector. The rendered
  output is bounded to the latest 200 matching messages.
- Asset, comment and version stay above the bottom status and Reset, Validate,
  Publish or Stop controls. These fields retain the same Core Qt property and
  signal bindings as the native controls.
- Narrow panels keep the two main lists and open details as a dismissible side
  pane. Native HTML controls and Radix tabs retain keyboard navigation and
  visible focus. Reduced-motion preferences disable movement.

The Qt pane is for real native controls and borrowed legacy tools. Thread and
runtime diagnostics belong to the external showcase stage, not to the
publisher's normal user interface. See [showcase](showcase.md) for reproduction
and [acceptance](acceptance.md) for verification limits.
