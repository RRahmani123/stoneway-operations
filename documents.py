"""Blue Stoneway reference layout for browser previews and downloadable PDFs."""
from html import escape
from io import BytesIO
from textwrap import dedent
from datetime import date
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, KeepTogether
from reportlab.graphics.shapes import Drawing, Polygon, Rect, String
from stoneway_data import calc, money, paid, balance, latest, cents, decimal

BLUE = "#226eae"
GREEN = "#81b43b"
BORDER = "#5d6670"
TITLE = {"Quote": "Quotation", "Contract": "Contract Agreement", "Invoice": "Invoice"}


def e(x):
    return escape(str(x if x is not None else ""))


def pretty_date(value):
    try:
        d = date.fromisoformat(value)
        return d.strftime("%b %d, %Y")
    except (ValueError, TypeError):
        return "—"


def detail_rows(doc, version, rev):
    kind = doc["type"]
    quote = doc["number"] if kind == "Quote" else doc.get("quoteNumber") or (doc.get("sourceNumber") if kind == "Contract" else "")
    rows = [("Quote No.", quote or "—")]
    if kind != "Quote":
        rows.append(("Contract No.", doc["number"] if kind == "Contract" else doc.get("sourceNumber", "—")))
    if kind == "Invoice":
        rows.append(("Invoice No.", doc["number"]))
    rows += [("Revision", f"R{rev:02d}"), ("Completion", pretty_date(version.get("completion")))]
    if doc.get("sourceRevision"):
        rows.append(("Source revision", f"{doc.get('sourceNumber','—')} / R{doc['sourceRevision']:02d}"))
    if kind == "Invoice":
        rows.append(("Due date", pretty_date(version.get("due"))))
    return rows


def recipient_rows(v):
    return [("Name", v.get("client")), ("Address", v.get("address")), ("Phone", v.get("phone")),
            ("Date", pretty_date(v.get("date"))), ("Project", v.get("title")), ("Email", v.get("email"))]


def footer_rows(doc, v, rev, company):
    company_rows = [("Company name", company.get("name")), ("HST No.", company.get("hst") or "—"),
                    ("Phone No.", company.get("phone")), ("Email", company.get("email"))]
    if company.get("address"):
        company_rows.append(("Address", company["address"]))
    total = calc(v)["total"]
    deposit = v.get("deposit", 0)
    payment = [("Payment type", v.get("payment") or company.get("payment")), ("Email", company.get("email")), ("Deposit terms", money(deposit))]
    if doc["type"] == "Invoice":
        current = rev == doc.get("currentRevision", len(doc.get("versions", [])))
        payment.extend([("Payments received", money(paid(doc)) if current else "—"),
                        ("Balance due", money(balance(doc)) if current else "—")])
    else:
        payment.append(("Balance after deposit", money(max(0, cents(total)-cents(deposit)))))
    return company_rows, payment


def total_rows(v):
    p = calc(v)
    return [("Subtotal", money(p["subtotal"])), ("Discount", money(p["discount"])),
            (f"HST ({v.get('tax', 13):g}%)", money(p["hst"])), ("Total CAD", money(p["total"]))]


def html_table(rows, klass=""):
    return '<table class="sw-doc-table '+klass+'"><tbody>'+''.join(f'<tr><th scope="row">{e(a)}</th><td>{e(b or "—")}</td></tr>' for a,b in rows)+'</tbody></table>'


def html_preview(doc, v, rev):
    company = v.get("company") or {}
    co, pay = footer_rows(doc, v, rev, company)
    rows = "".join(f'<tr><td>{e(x["desc"])}</td><td class="num">{e(format(float(x["qty"]), "g"))}</td><td class="num">{money(x["price"])}</td><td class="num">{money(decimal(x["qty"])*decimal(x["price"]))}</td></tr>' for x in v["items"])
    rows += '<tr class="blank"><td>&nbsp;</td><td></td><td></td><td></td></tr>' * max(0, 7-len(v["items"]))
    signatures = '<div class="sw-sign"><span>Client signature / Date</span><span>Stoneway representative / Date</span></div>' if doc["type"] == "Contract" else ""
    return dedent(f'''
    <article class="sw-paper">
      <div class="sw-paper-heading"><span>{e(company.get("name","Stoneway Landscaping & Renovation"))}</span><strong>{TITLE[doc["type"]]}</strong></div>
      <div class="sw-paper-top"><div>{html_table(detail_rows(doc,v,rev))}
      <div class="sw-recipient">RECIPIENT</div>{html_table(recipient_rows(v),"recipient")}</div>
      <div class="sw-wordmark"><div class="sw-mark"><i></i><b></b><em></em></div><strong>STONEWAY</strong><small>LANDSCAPE &amp; RENOVATION</small></div></div>
      <table class="sw-doc-table sw-items"><thead><tr><th>Descriptions</th><th>Qty</th><th>Price</th><th>Total</th></tr></thead><tbody>{rows}</tbody></table>
      <div class="sw-paper-summary"><div><b>Note to Client</b><div class="sw-note">{e(v.get("notes",""))}</div></div>{html_table(total_rows(v),"totals")}</div>
      <div class="sw-paper-foot"><div><div class="sw-blue-title">Company Details</div>{html_table(co,"foot")}</div><div><div class="sw-blue-title">Payment Details</div>{html_table(pay,"foot")}</div></div>
      {signatures}
    </article>''').strip()


def pdf_bytes(doc, v, rev):
    company = v.get("company") or {}
    buf = BytesIO()
    pdf = SimpleDocTemplate(buf, pagesize=letter, rightMargin=31, leftMargin=31, topMargin=28, bottomMargin=28,
                            title=f"{doc['number']} R{rev:02d}", author=company.get("name","Stoneway"))
    width = 550
    blue, green, edge = colors.HexColor(BLUE), colors.HexColor(GREEN), colors.HexColor(BORDER)
    normal = ParagraphStyle("Normal", fontName="Helvetica", fontSize=9.1, leading=11.5, textColor=colors.HexColor("#15212a"), spaceAfter=0, splitLongWords=True)
    right = ParagraphStyle("Right", parent=normal, alignment=TA_RIGHT)
    white = ParagraphStyle("White", parent=normal, textColor=colors.white, fontName="Helvetica-Bold")
    heading = ParagraphStyle("Title", parent=normal, fontSize=14, leading=17, fontName="Helvetica")
    hright = ParagraphStyle("Title right", parent=heading, alignment=TA_RIGHT, fontName="Helvetica-Bold")
    bold = ParagraphStyle("Bold", parent=normal, fontName="Helvetica-Bold")
    def p(v, style=normal):
        return Paragraph(e(v or "").replace("\n","<br/>"), style)
    def tbl(rows, widths, labels_blue=True, values_right=False, header=None):
        vals=[]
        if header:
            vals.append([p(header, white),""])
        for label, val in rows:
            vals.append([p(label,white if labels_blue else normal), p(val or "—",right if values_right else normal)])
        style=[("GRID",(0,0),(-1,-1),0.55,edge),("VALIGN",(0,0),(-1,-1),"MIDDLE"),
               ("LEFTPADDING",(0,0),(-1,-1),5),("RIGHTPADDING",(0,0),(-1,-1),5),
               ("TOPPADDING",(0,0),(-1,-1),3.0),("BOTTOMPADDING",(0,0),(-1,-1),3.0)]
        if labels_blue:
            style.append(("BACKGROUND",(0,0),(0,-1),blue))
        if header:
            style.extend([("SPAN",(0,0),(1,0)),("BACKGROUND",(0,0),(-1,0),blue)])
        t=Table(vals,colWidths=widths,hAlign="LEFT");t.setStyle(TableStyle(style));return t
    story=[]
    head=Table([[p(company.get("name","Stoneway Landscaping & Renovation"),heading),p(TITLE[doc["type"]],hright)]],colWidths=[330,220])
    head.setStyle(TableStyle([("LINEBELOW",(0,0),(-1,-1),1.6,colors.black),("LEFTPADDING",(0,0),(-1,-1),0),("RIGHTPADDING",(0,0),(-1,-1),0),("BOTTOMPADDING",(0,0),(-1,-1),6),("VALIGN",(0,0),(-1,-1),"BOTTOM")]))
    story.extend([head,Spacer(1,10)])
    logo=Drawing(282,134)
    logo.add(Polygon([15,57,14,73,25,92,46,106,68,117,85,134,82,111,65,86,36,70],fillColor=green,strokeColor=None))
    logo.add(Polygon([16,57,30,82,55,102,85,134,63,95,42,79],fillColor=colors.white,strokeColor=None))
    logo.add(Polygon([43,61,62,88,114,88,91,61],fillColor=green,strokeColor=None))
    logo.add(Polygon([102,61,140,92,179,61,160,61,140,78,120,61],fillColor=green,strokeColor=None))
    logo.add(Rect(136,61,10,12,fillColor=green,strokeColor=None))
    logo.add(String(140,26,"STONEWAY",fontName="Helvetica-Bold",fontSize=36,fillColor=green,textAnchor="middle"))
    logo.add(String(140,8,"LANDSCAPE & RENOVATION",fontName="Helvetica-Bold",fontSize=12,fillColor=colors.HexColor("#15212a"),textAnchor="middle"))
    left=[tbl(detail_rows(doc,v,rev),[90,148]),Spacer(1,6),p("RECIPIENT",bold),Spacer(1,3),tbl(recipient_rows(v),[72,166])]
    top=Table([[left,logo]],colWidths=[250,300],hAlign="LEFT")
    top.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"MIDDLE"),("LEFTPADDING",(0,0),(-1,-1),0),("RIGHTPADDING",(0,0),(-1,-1),0),("TOPPADDING",(0,0),(-1,-1),0),("BOTTOMPADDING",(0,0),(-1,-1),0)]))
    story.extend([top,Spacer(1,10)])
    header=[p("Descriptions",white),p("Qty",white),p("Price",white),p("Total",white)]
    items=[header]+[[p(x["desc"]),p(format(float(x["qty"]),"g"),right),p(money(x["price"]),right),p(money(decimal(x["qty"])*decimal(x["price"])),right)] for x in v["items"]]
    items.extend([["","","",""] for _ in range(max(0,7-len(v["items"])))])
    item_table=Table(items,colWidths=[286,56,104,104],repeatRows=1,hAlign="LEFT")
    item_table.setStyle(TableStyle([("GRID",(0,0),(-1,-1),0.55,edge),("BACKGROUND",(0,0),(-1,0),blue),
                                    ("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),5),
                                    ("RIGHTPADDING",(0,0),(-1,-1),5),("TOPPADDING",(0,0),(-1,-1),5),
                                    ("BOTTOMPADDING",(0,0),(-1,-1),5)]))
    story.extend([item_table,Spacer(1,10)])
    note=Table([[p(v.get("notes",""))]],colWidths=[308],minRowHeights=[55])
    note.setStyle(TableStyle([("BOX",(0,0),(-1,-1),0.6,edge),("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),5)]))
    total=tbl(total_rows(v),[116,108],values_right=True)
    total.setStyle(TableStyle([("BACKGROUND",(1,-1),(1,-1),colors.HexColor("#e7f1fb")),("LINEABOVE",(0,-1),(-1,-1),1.0,edge)]))
    summary=Table([[[p("Note to Client",bold),Spacer(1,3),note], total]],colWidths=[322,228],hAlign="LEFT")
    summary.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),0),("RIGHTPADDING",(0,0),(-1,-1),0),("TOPPADDING",(0,0),(-1,-1),0),("BOTTOMPADDING",(0,0),(-1,-1),0)]))
    story.extend([summary,Spacer(1,10)])
    co,pay=footer_rows(doc,v,rev,company)
    bottom=Table([[tbl(co,[100,175],False,header="Company Details"),tbl(pay,[108,167],False,header="Payment Details")]],colWidths=[275,275],hAlign="LEFT")
    bottom.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),0),("RIGHTPADDING",(0,0),(-1,-1),0),("TOPPADDING",(0,0),(-1,-1),0),("BOTTOMPADDING",(0,0),(-1,-1),0)]))
    story.append(bottom)
    if doc["type"]=="Contract":
        story.append(Spacer(1,30))
        sign=Table([[p("Client signature / Date"),p("Stoneway representative / Date")]],colWidths=[275,275])
        sign.setStyle(TableStyle([("LINEABOVE",(0,0),(-1,0),0.5,edge),("TOPPADDING",(0,0),(-1,-1),6)]))
        story.append(sign)
    pdf.build(story)
    return buf.getvalue()
