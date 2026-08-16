from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import base64, io

ROW_H = 0.023
HDR_H = 0.030
PAD   = 0.008
COL_W = 0.28
HDR_CLR = "#1a6496"
PK_CLR  = "#fff3cd"
FK_CLR  = "#d4edda"
NRM_CLR = "#ffffff"
BDR_CLR = "#333333"

tables = {
    "SalesLT_Product": {
        "cols": [("PK","ProductID"),("  ","Name"),("  ","ProductNumber"),
                 ("  ","Color"),("  ","StandardCost"),("  ","ListPrice"),
                 ("  ","Size"),("  ","Weight"),
                 ("FK","ProductCategoryID"),("FK","ProductModelID")],
        "pos": (0.01, 0.52),
    },
    "SalesLT_SalesOrderDetail": {
        "cols": [("FK","SalesOrderID"),("PK","SalesOrderDetailID"),("  ","OrderQty"),
                 ("FK","ProductID"),("  ","UnitPrice"),("  ","UnitPriceDiscount"),("  ","LineTotal")],
        "pos": (0.01, 0.28),
    },
    "SalesLT_Customer": {
        "cols": [("PK","CustomerID"),("  ","Title"),("  ","FirstName"),
                 ("  ","MiddleName"),("  ","LastName"),("  ","Suffix"),
                 ("  ","CompanyName"),("  ","EmailAddress"),("  ","Phone")],
        "pos": (0.01, 0.01),
    },
    "SalesLT_ProductCategory": {
        "cols": [("PK","ProductCategoryID"),("FK","ParentProductCategoryID"),("  ","Name")],
        "pos": (0.36, 0.74),
    },
    "SalesLT_ProductModel": {
        "cols": [("PK","ProductModelID"),("  ","Name"),("  ","CatalogDescription")],
        "pos": (0.36, 0.58),
    },
    "SalesLT_SalesOrderHeader": {
        "cols": [("PK","SalesOrderID"),("  ","OrderDate"),("  ","DueDate"),
                 ("  ","ShipDate"),("  ","Status"),
                 ("FK","CustomerID"),("FK","ShipToAddressID"),("FK","BillToAddressID"),
                 ("  ","SubTotal"),("  ","TaxAmt"),("  ","Freight"),("  ","TotalDue")],
        "pos": (0.36, 0.18),
    },
    "SalesLT_CustomerAddress": {
        "cols": [("FK","CustomerID"),("FK","AddressID"),("  ","AddressType")],
        "pos": (0.36, 0.05),
    },
    "SalesLT_ProductDescription": {
        "cols": [("PK","ProductDescriptionID"),("  ","Description")],
        "pos": (0.71, 0.74),
    },
    "SalesLT_ProductModelProductDescription": {
        "cols": [("FK","ProductModelID"),("FK","ProductDescriptionID"),("PK","Culture")],
        "pos": (0.71, 0.58),
    },
    "SalesLT_Address": {
        "cols": [("PK","AddressID"),("  ","AddressLine1"),("  ","AddressLine2"),
                 ("  ","City"),("  ","StateProvince"),("  ","CountryRegion"),("  ","PostalCode")],
        "pos": (0.71, 0.18),
    },
}

fks = [
    ("SalesLT_Product",                        "ProductCategoryID",    "SalesLT_ProductCategory"),
    ("SalesLT_Product",                        "ProductModelID",       "SalesLT_ProductModel"),
    ("SalesLT_ProductModelProductDescription", "ProductModelID",       "SalesLT_ProductModel"),
    ("SalesLT_ProductModelProductDescription", "ProductDescriptionID", "SalesLT_ProductDescription"),
    ("SalesLT_SalesOrderDetail",               "SalesOrderID",         "SalesLT_SalesOrderHeader"),
    ("SalesLT_SalesOrderDetail",               "ProductID",            "SalesLT_Product"),
    ("SalesLT_SalesOrderHeader",               "CustomerID",           "SalesLT_Customer"),
    ("SalesLT_SalesOrderHeader",               "ShipToAddressID",      "SalesLT_Address"),
    ("SalesLT_CustomerAddress",                "CustomerID",           "SalesLT_Customer"),
    ("SalesLT_CustomerAddress",                "AddressID",            "SalesLT_Address"),
]

fig, ax = plt.subplots(figsize=(24, 18))
ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
fig.patch.set_facecolor("#eef2f7")

box_meta = {}

for tname, tdata in tables.items():
    x0, y0 = tdata["pos"]
    cols    = tdata["cols"]
    h       = HDR_H + len(cols) * ROW_H + 2 * PAD
    y_top   = y0 + h

    ax.add_patch(mpatches.FancyBboxPatch(
        (x0, y_top - HDR_H), COL_W, HDR_H,
        boxstyle="square,pad=0", lw=1, ec=BDR_CLR, fc=HDR_CLR, zorder=3))
    ax.text(x0 + COL_W/2, y_top - HDR_H/2, tname,
            ha="center", va="center", fontsize=6.8, fontweight="bold",
            color="white", zorder=4)

    for i, (kind, col) in enumerate(cols):
        ry  = y_top - HDR_H - PAD - (i + 1) * ROW_H
        clr = PK_CLR if kind=="PK" else FK_CLR if kind=="FK" else NRM_CLR
        ax.add_patch(mpatches.FancyBboxPatch(
            (x0, ry), COL_W, ROW_H,
            boxstyle="square,pad=0", lw=0.5, ec="#bbbbbb", fc=clr, zorder=3))
        bc = "#856404" if kind=="PK" else "#155724" if kind=="FK" else "#999"
        ax.text(x0+0.005, ry+ROW_H/2, kind, ha="left", va="center",
                fontsize=5.8, color=bc, fontweight="bold", zorder=4)
        ax.text(x0+0.030, ry+ROW_H/2, col, ha="left", va="center",
                fontsize=6.0, color="#111", zorder=4)

    ax.add_patch(mpatches.FancyBboxPatch(
        (x0, y0), COL_W, h,
        boxstyle="square,pad=0", lw=1.4, ec=BDR_CLR, fc="none", zorder=5))

    cy_hdr = y_top - HDR_H / 2
    box_meta[tname] = (x0, x0+COL_W, cy_hdr, y0, y_top)

def edge_points(src, dst):
    sx0, sx1, sy, _, _ = box_meta[src]
    dx0, dx1, dy, _, _ = box_meta[dst]
    if abs(sx1 - dx0) < abs(sx0 - dx1):
        return (sx1, sy), (dx0, dy)
    else:
        return (sx0, sy), (dx1, dy)

for src, _, dst in fks:
    if src not in box_meta or dst not in box_meta:
        continue
    (sx, sy), (dx, dy) = edge_points(src, dst)
    ax.annotate("",
        xy=(dx, dy), xytext=(sx, sy),
        arrowprops=dict(arrowstyle="-|>", color="#c0392b", lw=1.3,
                        connectionstyle="arc3,rad=0.08"),
        zorder=2)

lx, ly = 0.01, 0.97
ax.text(lx, ly, "Legend:", fontsize=8, fontweight="bold", color="#222")
ly -= 0.025
for clr, lbl in [(PK_CLR,"PK  Primary Key"), (FK_CLR,"FK  Foreign Key"), (NRM_CLR,"      Column")]:
    ax.add_patch(mpatches.FancyBboxPatch((lx, ly-0.018), 0.13, 0.020,
        boxstyle="square,pad=0", lw=0.8, ec="#aaa", fc=clr))
    ax.text(lx+0.004, ly-0.008, lbl, fontsize=7, va="center", color="#222")
    ly -= 0.028

ax.set_title("AdventureWorksLT2019 — Database Schema", fontsize=15,
             fontweight="bold", pad=12, color="#1a3c5e")
plt.tight_layout()

# Save as high-res PNG
buf = io.BytesIO()
plt.savefig(buf, format='png', dpi=220, bbox_inches="tight", facecolor=fig.get_facecolor())
buf.seek(0)
b64 = base64.b64encode(buf.read()).decode()

html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<title>AdventureWorksLT2019 Schema</title>
<style>
  body {{ margin: 0; background: #eef2f7; display: flex; flex-direction: column; align-items: center; font-family: Arial, sans-serif; }}
  h2 {{ margin: 16px 0 8px; color: #1a3c5e; }}
  p.hint {{ color: #555; font-size: 13px; margin: 0 0 12px; }}
  .zoom-controls {{ display: flex; gap: 8px; margin-bottom: 10px; }}
  button {{ padding: 6px 14px; font-size: 14px; cursor: pointer; border: 1px solid #1a6496; border-radius: 4px; background: #fff; color: #1a6496; }}
  button:hover {{ background: #1a6496; color: #fff; }}
  #canvas-wrap {{ overflow: auto; border: 1px solid #ccc; max-width: 98vw; max-height: 82vh; background: #eef2f7; }}
  img#schema {{ display: block; }}
</style>
</head>
<body>
<h2>AdventureWorksLT2019 — Database Schema</h2>
<p class="hint">Use the buttons or scroll to zoom. Click and drag to pan.</p>
<div class="zoom-controls">
  <button onclick="zoom(1.25)">＋ Zoom In</button>
  <button onclick="zoom(0.8)">－ Zoom Out</button>
  <button onclick="reset()">Reset</button>
</div>
<div id="canvas-wrap">
  <img id="schema" src="data:image/png;base64,{b64}" alt="Schema Diagram">
</div>
<script>
let scale = 1;
const img = document.getElementById('schema');
const wrap = document.getElementById('canvas-wrap');
const origW = img.naturalWidth || img.width;
const origH = img.naturalHeight || img.height;

function zoom(factor, cx, cy) {{
  // cx, cy: zoom center relative to wrap viewport (default: center)
  const prevScale = scale;
  scale = Math.min(Math.max(scale * factor, 0.1), 20);
  if (cx === undefined) cx = wrap.clientWidth  / 2;
  if (cy === undefined) cy = wrap.clientHeight / 2;
  const ratio = scale / prevScale;
  img.style.width  = (origW * scale) + 'px';
  img.style.height = (origH * scale) + 'px';
  wrap.scrollLeft = (wrap.scrollLeft + cx) * ratio - cx;
  wrap.scrollTop  = (wrap.scrollTop  + cy) * ratio - cy;
}}

function reset() {{
  scale = 1;
  img.style.width  = '';
  img.style.height = '';
  wrap.scrollLeft = 0;
  wrap.scrollTop  = 0;
}}

// Mouse-wheel zoom centered on cursor
wrap.addEventListener('wheel', function(e) {{
  e.preventDefault();
  const rect = wrap.getBoundingClientRect();
  zoom(e.deltaY < 0 ? 1.1 : 0.9,
       e.clientX - rect.left,
       e.clientY - rect.top);
}}, {{ passive: false }});

// Drag-to-pan
let dragging = false, startX, startY, scrollLeft, scrollTop;
wrap.addEventListener('mousedown', e => {{
  dragging = true;
  startX = e.pageX - wrap.offsetLeft;
  startY = e.pageY - wrap.offsetTop;
  scrollLeft = wrap.scrollLeft;
  scrollTop = wrap.scrollTop;
  wrap.style.cursor = 'grabbing';
}});
window.addEventListener('mouseup', () => {{ dragging = false; wrap.style.cursor = ''; }});
wrap.addEventListener('mousemove', e => {{
  if (!dragging) return;
  e.preventDefault();
  wrap.scrollLeft = scrollLeft - (e.pageX - wrap.offsetLeft - startX);
  wrap.scrollTop  = scrollTop  - (e.pageY - wrap.offsetTop  - startY);
}});
</script>
</body>
</html>"""

with open(str(Path(__file__).parent / 'schema_zoomable.html'), 'w') as f:
    f.write(html)

print("Done: schema_zoomable.html")
