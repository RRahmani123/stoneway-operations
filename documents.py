"""Blue Stoneway reference layout for browser previews and downloadable PDFs."""
from html import escape
from base64 import b64encode
from pathlib import Path
from functools import lru_cache
from io import BytesIO
from textwrap import dedent
from datetime import date
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, BaseDocTemplate, PageTemplate, Frame, Table, TableStyle, Paragraph, Spacer, KeepTogether, PageBreak
from reportlab.platypus import Image as PDFImage
from reportlab.lib.utils import ImageReader
from stoneway_data import calc, money, paid, balance, latest, decimal, grouped_work, line_amount, task_amount, deposit_amount

STONEWAY_RELEASE = "11.3"

BLUE = "#226eae"
GREEN = "#81b43b"
BORDER = "#5d6670"
TITLE = {"Quote": "Quotation", "Contract": "Contract Agreement", "Invoice": "Invoice"}

LOGO_PATH = Path(__file__).resolve().with_name("stoneway_logo.jpg")


@lru_cache(maxsize=1)
def logo_bytes():
    """Original supplied image; no generated geometry or recoloring."""
    return LOGO_PATH.read_bytes()


@lru_cache(maxsize=1)
def logo_html():
    encoded=b64encode(logo_bytes()).decode("ascii")
    return '<div class="sw-wordmark"><img class="sw-brand-logo" src="data:image/jpeg;base64,'+encoded+'" alt="Stoneway Landscape &amp; Renovation" style="display:block;width:100%;height:auto;object-fit:contain;margin:0 auto" /></div>'


def _pdf_logo(width=282):
    data=logo_bytes()
    w,h=ImageReader(BytesIO(data)).getSize()
    return PDFImage(BytesIO(data),width=width,height=width*h/w,hAlign="CENTER")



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
    rows = [("Project ID", doc.get("projectCode") or "—"), ("Quote No.", quote or "—")]
    if kind != "Quote":
        rows.append(("Contract No.", doc["number"] if kind == "Contract" else doc.get("sourceNumber", "—")))
    if kind == "Invoice":
        rows.append(("Invoice No.", doc["number"]))
    rows.append(("Revision", f"R{rev:02d}"))
    if kind == "Quote":
        rows.append(("Approx. start date", pretty_date(version.get("approximateStart"))))
    else:
        rows.append(("Completion", pretty_date(version.get("completion"))))
    if doc.get("sourceRevision"):
        rows.append(("Source revision", f"{doc.get('sourceNumber','—')} / R{doc['sourceRevision']:02d}"))
    if kind == "Invoice":
        rows.append(("Due date", pretty_date(version.get("due"))))
    return rows


def recipient_rows(v):
    return [("Name", v.get("client")), ("Address", v.get("address")), ("Phone", v.get("phone")),
            ("Date", pretty_date(v.get("date"))), ("Project", v.get("title")), ("Email", v.get("email"))]


def footer_rows(doc, v, rev, company):
    company_rows = [("Company name", company.get("name"))]
    if doc["type"] == "Invoice":
        company_rows.append(("HST No.", company.get("hst") or "—"))
    company_rows.extend([("Phone No.", company.get("phone")), ("Email", company.get("email"))])
    if company.get("address"):
        company_rows.append(("Address", company["address"]))
    deposit=money(deposit_amount(v))
    if v.get("depositMode")=="percentage":
        rate=format(decimal(v["depositPercent"]).normalize(),"f")
        deposit=f"{rate}% ({deposit})"
    payment = [("Payment type", v.get("payment") or company.get("payment")), ("Email", company.get("email")), ("Deposit terms" if doc["type"] == "Invoice" else "Required deposit", deposit)]
    if doc["type"] == "Invoice":
        current = rev == doc.get("currentRevision", len(doc.get("versions", [])))
        payment.extend([("Payments received", money(paid(doc)) if current else "—"),
                        ("Balance due", money(balance(doc)) if current else "—")])
    return company_rows, payment


def total_rows(v):
    p = calc(v)
    return [("Subtotal", money(p["subtotal"])), ("Discount", money(p["discount"])),
            (f"HST ({v.get('tax', 13):g}%)", money(p["hst"])), ("Total CAD", money(p["total"]))]


def html_table(rows, klass=""):
    return '<table class="sw-doc-table '+klass+'"><tbody>'+''.join(f'<tr><th scope="row">{e(a)}</th><td>{e(b or "—")}</td></tr>' for a,b in rows)+'</tbody></table>'


def agreement_page_html(doc, v, rev):
    details = v.get("contractDetails")
    company = v.get("company") or {}
    ref = f"{doc.get('projectCode') or '—'} · {doc['number']} · R{rev:02d} · Quote {doc.get('quoteNumber') or doc.get('sourceNumber') or '—'} / R{doc.get('sourceRevision', 1):02d}"
    if not details:
        return f'<article class="sw-paper sw-agreement"><div class="sw-paper-heading"><span>Contract Agreement</span><strong>Terms and Conditions</strong></div><div class="sw-agreement-reference">{e(ref)}</div><p>Terms and conditions were not recorded in this legacy revision. Create a new revision to add them.</p></article>'
    clauses = "".join(f'<section class="sw-clause"><strong>{i}. {e(term["title"])}</strong><p>{e(term["body"])}</p></section>' for i,term in enumerate(details.get("terms", []),1))
    particulars=""
    if details.get("projectType") or details.get("invoiceDays") or details.get("paymentSchedule"):
        rows=[]
        if details.get("projectType"):rows.append(("Project type",details["projectType"]))
        if details.get("invoiceDays"):rows.append(("Invoice payment period",f"Net {details['invoiceDays']} calendar days from receipt, subject to law"))
        if details.get("paymentSchedule"):rows.append(("Payment schedule",details["paymentSchedule"]))
        particulars='<div class="sw-clause">'+html_table(rows)+'</div>'
    extra = '<section class="sw-clause"><strong>Special conditions / project-specific details</strong><p>'+e(details["specialConditions"])+'</p></section>' if details.get("specialConditions") else ""
    def sign_block(label,name,role):
        return f'<div class="sw-sign-block"><div class="sw-blue-title">{e(label)}</div><div class="sw-sign-name"><b>{e(name or "Printed name: ____________________")}</b><br>{e(role)}</div><div class="sw-sign-line">Signature</div><div class="sw-date-line">Date</div></div>'
    return f"""<article class="sw-paper sw-agreement">
      <div class="sw-paper-heading"><span>{e(company.get('name','Stoneway Landscaping & Renovation'))}</span><strong>Terms and Conditions</strong></div>
      <div class="sw-agreement-reference">{e(ref)}<br>{e(v.get('title'))} · {e(v.get('client'))}<br>Planned start: {e(pretty_date(details.get('startDate')))} &nbsp; | &nbsp; Target completion: {e(pretty_date(v.get('completion')))}</div>
      {particulars}{clauses}{extra}
      <section class="sw-agreement-accept"><strong>Agreement and acceptance</strong><p>The parties acknowledge the commercial schedule, referenced quotation revision, and terms and conditions forming this agreement. Sign below to indicate acceptance.</p>
      <div class="sw-signature-grid">{sign_block("CLIENT",details.get("clientSignatory") or v.get("client"),"Client / authorized signatory")}{sign_block("COMPANY",details.get("companySignatory"),details.get("companyTitle") or "Authorized representative")}</div></section>
    </article>"""


# Measured commercial pagination shared by quotations and grouped schedules.
# Legacy contracts and invoices retain their original flat layout.
QUOTE_WIDTH = 550
QUOTE_TOP = 764
QUOTE_BOTTOM = 50
QUOTE_HEIGHT = QUOTE_TOP - QUOTE_BOTTOM


def _quote_layout(doc, v, rev):
    company = v.get("company") or {}
    grouped=grouped_work(v)
    kind=doc["type"]
    blue, green, edge = colors.HexColor(BLUE), colors.HexColor(GREEN), colors.HexColor(BORDER)
    normal = ParagraphStyle("Quote normal", fontName="Helvetica", fontSize=9.1, leading=11.5,
                            textColor=colors.HexColor("#15212a"), splitLongWords=True)
    right = ParagraphStyle("Quote right", parent=normal, alignment=TA_RIGHT)
    white = ParagraphStyle("Quote white", parent=normal, textColor=colors.white, fontName="Helvetica-Bold")
    bold = ParagraphStyle("Quote bold", parent=normal, fontName="Helvetica-Bold")
    heading = ParagraphStyle("Quote heading", parent=normal, fontSize=14, leading=17)
    hright = ParagraphStyle("Quote heading right", parent=heading, alignment=TA_RIGHT, fontName="Helvetica-Bold")

    def p(value, style=normal):
        return Paragraph(e(value if value is not None else "").replace("\n", "<br/>"), style)

    def height(parts):
        return sum(part.wrap(QUOTE_WIDTH, 1000000)[1] for part in parts)

    def table(rows, widths, labels_blue=True, values_right=False, header=None):
        values = [[p(header, white), ""]] if header else []
        values.extend([p(label, white if labels_blue else normal), p(value or "—", right if values_right else normal)]
                      for label, value in rows)
        style = [("GRID", (0,0), (-1,-1), .55, edge), ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
                 ("LEFTPADDING", (0,0), (-1,-1), 5), ("RIGHTPADDING", (0,0), (-1,-1), 5),
                 ("TOPPADDING", (0,0), (-1,-1), 3), ("BOTTOMPADDING", (0,0), (-1,-1), 3)]
        if labels_blue:
            style.append(("BACKGROUND", (0,0), (0,-1), blue))
        if header:
            style += [("SPAN", (0,0), (1,0)), ("BACKGROUND", (0,0), (-1,0), blue)]
        t = Table(values, colWidths=widths, hAlign="LEFT")
        t.setStyle(TableStyle(style))
        return t

    no_padding = [("LEFTPADDING", (0,0), (-1,-1), 0), ("RIGHTPADDING", (0,0), (-1,-1), 0),
                  ("TOPPADDING", (0,0), (-1,-1), 0), ("BOTTOMPADDING", (0,0), (-1,-1), 0)]
    def head(continued):
        label = TITLE[kind]+(" (continued)" if continued else "")
        t = Table([[p(company.get("name", "Stoneway Landscaping & Renovation"), heading), p(label, hright)]],
                  colWidths=[320,230])
        t.setStyle(TableStyle(no_padding + [("LINEBELOW", (0,0), (-1,-1), 1.6, colors.black),
                                            ("BOTTOMPADDING", (0,0), (-1,-1), 6),
                                            ("VALIGN", (0,0), (-1,-1), "BOTTOM")]))
        return t

    logo=_pdf_logo()
    left=[table(detail_rows(doc,v,rev),[112,126]),Spacer(1,6),p("RECIPIENT",bold),Spacer(1,3),
          table(recipient_rows(v),[72,166])]
    top=Table([[left,logo]],colWidths=[250,300],hAlign="LEFT")
    top.setStyle(TableStyle(no_padding + [("VALIGN",(0,0),(-1,-1),"MIDDLE")]))
    first_head=[head(False),Spacer(1,10),top,Spacer(1,10)]
    reference = f"{doc.get('projectCode') or '—'} | {kind} {doc['number']} | Revision R{rev:02d} | {v.get('client','')}"
    later_head=[head(True),Spacer(1,8),p(reference,bold),Spacer(1,3),p(v.get("title")),Spacer(1,12)]

    bold_right=ParagraphStyle("Task subtotal",parent=bold,alignment=TA_RIGHT,textColor=blue)
    task_style=ParagraphStyle("Task title",parent=bold,textColor=blue)
    child_style=ParagraphStyle("Subtask description",parent=normal,leftIndent=7)

    def row_values(row):
        if row.get("blank"):
            return [""]*(5 if grouped is not None else 4)
        if row.get("kind")=="task":
            return [p(row["code"],task_style),p(row["desc"],task_style),"","",
                    p(money(row["amount"]),bold_right) if row.get("amount") is not None else ""]
        desc = ("(continued) " if row.get("continued") else "") + row["desc"]
        if grouped is not None:
            if row.get("continued"):
                return [p(row["code"]),p(desc,child_style),"","",""]
            qty=f"{format(float(row['qty']),'g')}\n{row['unit']}"
            return [p(row["code"]),p(desc,child_style),p(qty,right),
                    "" if row["hide"] else p(money(row["price"]),right),
                    "" if row["hide"] else p(money(line_amount(row)),right)]
        if row.get("continued"):
            return [p(desc), "", "", ""]
        return [p(desc),p(format(float(row["qty"]),"g"),right),p(money(row["price"]),right),
                p(money(line_amount(row)),right)]

    def item_table(rows):
        labels=["Item","Description of work","Qty / unit","Unit price","Total"] if grouped is not None else ["Descriptions","Qty","Price","Total"]
        data=[[p(label,white) for label in labels]]
        data.extend(row_values(row) for row in rows)
        widths=[43,242,76,91,98] if grouped is not None else [286,56,104,104]
        t=Table(data,colWidths=widths,repeatRows=1,hAlign="LEFT")
        style=[("GRID",(0,0),(-1,-1),.55,edge),("BACKGROUND",(0,0),(-1,0),blue),
               ("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),5),
               ("RIGHTPADDING",(0,0),(-1,-1),5),("TOPPADDING",(0,0),(-1,-1),5),
               ("BOTTOMPADDING",(0,0),(-1,-1),5)]
        for i,row in enumerate(rows,1):
            if row.get("kind")=="task":
                style.extend([("SPAN",(1,i),(3,i)),("BACKGROUND",(0,i),(-1,i),colors.HexColor("#e7f1fb"))])
        t.setStyle(TableStyle(style))
        return t

    header_height=height([item_table([])])
    def row_height(row):
        return height([item_table([row])])-header_height

    co,pay=footer_rows(doc,v,rev,company)
    bottom=Table([[table(co,[100,175],False,header="Company Details"),
                   table(pay,[108,167],False,header="Payment Details")]],colWidths=[275,275],hAlign="LEFT")
    bottom.setStyle(TableStyle(no_padding + [("VALIGN",(0,0),(-1,-1),"TOP")]))
    def note_box(text, width, continued, min_height):
        label="Note to Client (continued)" if continued else "Note to Client"
        box=Table([[p(text)]],colWidths=[width],minRowHeights=[min_height])
        box.setStyle(TableStyle([("BOX",(0,0),(-1,-1),.6,edge),("VALIGN",(0,0),(-1,-1),"TOP"),
                                 ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5)]))
        return [p(label,bold),Spacer(1,3),box]

    def summary_parts(text, continued):
        total=table(total_rows(v),[116,108],values_right=True)
        total.setStyle(TableStyle([("BACKGROUND",(1,-1),(1,-1),colors.HexColor("#e7f1fb")),
                                   ("LINEABOVE",(0,-1),(-1,-1),1.0,edge)]))
        summary=Table([[note_box(text,308,continued,55),total]],colWidths=[322,228],hAlign="LEFT")
        summary.setStyle(TableStyle(no_padding + [("VALIGN",(0,0),(-1,-1),"TOP")]))
        return [Spacer(1,10),summary,Spacer(1,10),bottom]

    def note_parts(text, continued):
        return [Spacer(1,10)]+note_box(text,550,continued,22)

    pages=[]
    def new_page():
        top_parts=first_head if not pages else later_head
        capacity=QUOTE_HEIGHT-height(top_parts)
        if capacity < header_height+30:
            raise ValueError("Company or recipient details are too long for the quotation page.")
        page={"heading":top_parts,"capacity":capacity,"rows":[],"row_height":0.,
              "note":None,"note_continued":False,"final":False}
        pages.append(page)
        return page
    page=new_page()
    later_capacity=QUOTE_HEIGHT-height(later_head)

    def remaining(page):
        return page["capacity"]-page["row_height"]-(header_height if page["rows"] else 0)

    def room_for_row(page):
        return remaining(page)-(0 if page["rows"] else header_height)

    def add_row(page,row):
        page["rows"].append(row)
        page["row_height"]+=row_height(row)

    def fit_prefix(text,measure,limit):
        """Split an oversized description/note at a word boundary where possible."""
        if measure(text)<=limit:
            return text,""
        lo,hi=0,len(text)
        while lo<hi:
            mid=(lo+hi+1)//2
            if measure(text[:mid])<=limit:
                lo=mid
            else:
                hi=mid-1
        if not lo:
            return "",text
        boundary=max(text.rfind(" ",0,lo+1),text.rfind("\n",0,lo+1))
        if boundary>int(lo*.65):
            lo=boundary
        return text[:lo].rstrip(),text[lo:].lstrip()

    # Fill each page with whole rows first; split only a row too tall to fit on
    # an otherwise empty continuation page. Money appears on its first fragment.
    if grouped is None:
        for item in v.get("items",[]):
            row={"desc":str(item.get("desc","")),"qty":item["qty"],"price":item["price"],"continued":False}
            while True:
                rh=row_height(row)
                if rh<=room_for_row(page)+.001:
                    add_row(page,row)
                    break
                if rh<=later_capacity-header_height+.001:
                    page=new_page()
                    add_row(page,row)
                    break
                def measure(text):
                    return row_height({**row,"desc":text})
                prefix,rest=fit_prefix(row["desc"],measure,room_for_row(page))
                if not prefix:
                    if not page["rows"] and page is not pages[0]:
                        raise ValueError("A quotation line cannot fit on the page.")
                    page=new_page()
                    continue
                add_row(page,{**row,"desc":prefix})
                if not rest:
                    break
                row={**row,"desc":rest,"continued":True}
                page=new_page()
    else:
        # Keep a main task heading with at least one subtask fragment. Repeat
        # the task heading without its subtotal on continuation pages.
        for task_index,(task,children) in enumerate(grouped,1):
            task_code=f"{task_index:02d}"
            title=task["title"] or "Untitled task"
            amount=task_amount(children)
            started=False
            def task_header(continued):
                return {"kind":"task","code":task_code,"desc":title+(" (continued)" if continued else ""),
                        "amount":None if continued else amount,"taskId":task["id"]}
            for child_index,item in enumerate(children,1):
                row={"kind":"subtask","code":f"{task_index}.{child_index}","taskId":task["id"],
                     "desc":str(item.get("desc","")),"qty":item["qty"],"price":item["price"],
                     "unit":item.get("unit","Lump sum"),"hide":not task.get("showPrices",True),"continued":False,
                     "taskTitle":title,"taskCode":task_code}
                while True:
                    needs_heading=not page["rows"] or page["rows"][-1].get("taskId")!=task["id"]
                    heading_row=task_header(started) if needs_heading else None
                    heading_height=row_height(heading_row) if heading_row else 0
                    available=room_for_row(page)-heading_height
                    rh=row_height(row)
                    if rh<=available+.001:
                        if heading_row:
                            add_row(page,heading_row)
                        add_row(page,row)
                        started=True
                        break
                    next_heading=task_header(started)
                    later_room=later_capacity-header_height-row_height(next_heading)
                    if rh<=later_room+.001 and page["rows"]:
                        page=new_page()
                        continue
                    # Split oversized descriptions at word boundaries; price and
                    # quantity appear only on the first fragment.
                    prefix,rest=fit_prefix(row["desc"],lambda text:row_height({**row,"desc":text}),available)
                    if not prefix:
                        if not page["rows"] and page is not pages[0]:
                            raise ValueError("A subtask cannot fit on the page.")
                        page=new_page()
                        continue
                    if heading_row:
                        add_row(page,heading_row)
                    add_row(page,{**row,"desc":prefix})
                    started=True
                    if not rest:
                        break
                    row={**row,"desc":rest,"continued":True}
                    page=new_page()

    notes=str(v.get("notes") or "")
    continued=False
    # Extremely long notes are allowed to continue on their own pages. The
    # final note fragment, complete financial summary and payment details stay together.
    while height(summary_parts(notes,continued))>later_capacity+.001:
        prefix,rest=fit_prefix(notes,lambda t:height(note_parts(t,continued)),remaining(page))
        if not prefix:
            if not page["rows"] and page is not pages[0]:
                raise ValueError("The quotation note cannot fit on a page.")
            page=new_page()
            continue
        page["note"]=prefix
        page["note_continued"]=continued
        continued=True
        notes=rest or "See preceding page."
        page=new_page()

    final_height=height(summary_parts(notes,continued))
    if final_height>remaining(page)+.001:
        # Keep the last priced row with the summary where possible; do not
        # remove a row from a page if that would produce an empty continuation.
        last=page["rows"][-1] if len(page["rows"])>1 else None
        if grouped is not None:
            # Move the final subtask with a repeated heading only if its
            # prior heading still has at least one other subtask on that page.
            same=[r for r in page["rows"] if r.get("taskId")==last.get("taskId") and r.get("kind")=="subtask"] if last else []
            repeat={"kind":"task","code":last["taskCode"],"desc":last["taskTitle"]+" (continued)",
                    "amount":None,"taskId":last["taskId"]} if last and last.get("kind")=="subtask" else None
            if repeat and len(same)>1 and header_height+row_height(repeat)+row_height(last)+final_height<=later_capacity+.001:
                page["rows"].pop()
                page["row_height"]-=row_height(last)
                page=new_page()
                add_row(page,repeat)
                add_row(page,last)
            else:
                page=new_page()
        elif last and header_height+row_height(last)+final_height<=later_capacity+.001:
            page["rows"].pop()
            page["row_height"]-=row_height(last)
            page=new_page()
            add_row(page,last)
        else:
            page=new_page()

    # Preserve the familiar seven-row minimum on short one-page quotes, but
    # never create an extra page just to show empty lines.
    if len(pages)==1 and grouped is None:
        for _ in range(max(0,7-len(page["rows"]))):
            blank={"blank":True}
            extra=row_height(blank)+(0 if page["rows"] else header_height)
            if extra+final_height<=remaining(page)+.001:
                add_row(page,blank)
            else:
                break

    page["note"]=notes
    page["note_continued"]=continued
    page["final"]=True

    for page in pages:
        parts=list(page["heading"])
        if page["rows"]:
            parts.append(item_table(page["rows"]))
        if page["final"]:
            parts.extend(summary_parts(page["note"],page["note_continued"]))
        elif page["note"] is not None:
            parts.extend(note_parts(page["note"],page["note_continued"]))
        if height(parts)>QUOTE_HEIGHT+.01:
            raise ValueError("Quotation page layout exceeds the available printable area.")
        page["parts"]=parts
    return pages


def _quote_html(doc,v,rev):
    pages=_quote_layout(doc,v,rev)
    grouped="workTasks" in v
    kind=doc["type"]
    company=v.get("company") or {}
    co,pay=footer_rows(doc,v,rev,company)
    name=e(company.get("name","Stoneway Landscaping & Renovation"))
    result=[]
    for index,page in enumerate(pages,1):
        title=TITLE[kind]+(" (continued)" if index>1 else "")
        heading=f'<div class="sw-paper-heading"><span>{name}</span><strong>{title}</strong></div>'
        if index==1:
            heading+=f'''<div class="sw-paper-top"><div>{html_table(detail_rows(doc,v,rev))}
            <div class="sw-recipient">RECIPIENT</div>{html_table(recipient_rows(v),"recipient")}</div>
            {logo_html()}</div>'''
        else:
            heading+=f'<div style="font-size:12px;margin:0 0 12px"><b>{e(doc.get("projectCode") or "—")} | {e(kind)} {e(doc["number"])} | Revision R{rev:02d} | {e(v.get("client"))}</b><div>{e(v.get("title"))}</div></div>'
        rows=[]
        for row in page["rows"]:
            if row.get("blank"):
                rows.append('<tr class="blank"><td>&nbsp;</td><td></td><td></td><td></td></tr>')
            elif row.get("kind")=="task":
                total=money(row["amount"]) if row.get("amount") is not None else ""
                rows.append(f'<tr class="sw-task-row"><td>{e(row["code"])}</td><td colspan="3">{e(row["desc"])}</td><td class="num">{total}</td></tr>')
            elif grouped:
                if row.get("continued"):
                    rows.append(f'<tr class="sw-subtask-row"><td>{e(row["code"])}</td><td>(continued) {e(row["desc"])}</td><td></td><td></td><td></td></tr>')
                else:
                    price="" if row["hide"] else money(row["price"])
                    total="" if row["hide"] else money(line_amount(row))
                    rows.append(f'<tr class="sw-subtask-row"><td>{e(row["code"])}</td><td>{e(row["desc"])}</td><td class="num">{e(format(float(row["qty"]),"g"))}<div class="sw-unit">{e(row["unit"])}</div></td><td class="num">{price}</td><td class="num">{total}</td></tr>')
            elif row.get("continued"):
                rows.append(f'<tr><td>(continued) {e(row["desc"])}</td><td></td><td></td><td></td></tr>')
            else:
                rows.append(f'<tr><td>{e(row["desc"])}</td><td class="num">{e(format(float(row["qty"]),"g"))}</td><td class="num">{money(row["price"])}</td><td class="num">{money(line_amount(row))}</td></tr>')
        headings=["Item","Description of work","Qty / unit","Unit price","Total"] if grouped else ["Descriptions","Qty","Price","Total"]
        klass="sw-doc-table sw-items"+(" sw-grouped" if grouped else "")
        item_html=(f'<table class="{klass}"><thead><tr>'+"".join(f'<th>{h}</th>' for h in headings)+'</tr></thead><tbody>'+"".join(rows)+'</tbody></table>') if rows else ""

        extra=""
        if page["note"] is not None:
            note_label="Note to Client (continued)" if page["note_continued"] else "Note to Client"
            note=f'<div><b>{note_label}</b><div class="sw-note">{e(page["note"])}</div></div>'
            if page["final"]:
                extra=f'''<div class="sw-paper-summary">{note}{html_table(total_rows(v),"totals")}</div>
                <div class="sw-paper-foot"><div><div class="sw-blue-title">Company Details</div>{html_table(co,"foot")}</div><div><div class="sw-blue-title">Payment Details</div>{html_table(pay,"foot")}</div></div>'''
            else:
                extra=f'<div style="margin-top:13px">{note}</div>'
        cont="Continued on next page" if index<len(pages) else ""
        footer=f'''<div style="display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;border-top:1px solid #5d6670;margin-top:22px;padding-top:7px;font-size:10px;color:#5d6670">
        <span>{e(doc.get("projectCode") or "—")} | {e(doc["number"])} | R{rev:02d} | {e(TITLE[kind])}</span><span>{cont}</span><span>{("Commercial schedule · " if kind=="Contract" else "")}Page {index} of {len(pages)}</span></div>'''
        result.append(f'<article class="sw-paper">{heading}{item_html}{extra}{footer}</article>')
    return "".join(result)


def _quote_pdf(doc,v,rev):
    from reportlab.pdfgen.canvas import Canvas
    pages=_quote_layout(doc,v,rev)
    buf=BytesIO()
    canvas=Canvas(buf,pagesize=letter)
    canvas.setTitle(f"{doc['number']} R{rev:02d}")
    canvas.setAuthor((v.get("company") or {}).get("name","Stoneway"))
    for index,page in enumerate(pages,1):
        y=QUOTE_TOP
        for part in page["parts"]:
            _,h=part.wrapOn(canvas,QUOTE_WIDTH,1000000)
            y-=h
            part.drawOn(canvas,31,y)
        canvas.setStrokeColor(colors.HexColor(BORDER));canvas.setLineWidth(.5)
        canvas.line(31,30,581,30)
        canvas.setFillColor(colors.HexColor(BORDER));canvas.setFont("Helvetica",8)
        canvas.drawString(31,16,f"{doc.get('projectCode') or '—'} | {doc['number']} | R{rev:02d}")
        if index<len(pages):
            canvas.drawCentredString(306,16,"Continued on next page")
        canvas.drawRightString(581,16,f"Page {index} of {len(pages)}")
        canvas.showPage()
    canvas.save()
    return buf.getvalue()


def html_preview(doc, v, rev):
    if doc["type"]=="Quote" or "workTasks" in v:
        return _quote_html(doc,v,rev)+(agreement_page_html(doc,v,rev) if doc["type"]=="Contract" else "")
    company = v.get("company") or {}
    co, pay = footer_rows(doc, v, rev, company)
    rows = "".join(f'<tr><td>{e(x["desc"])}</td><td class="num">{e(format(float(x["qty"]), "g"))}</td><td class="num">{money(x["price"])}</td><td class="num">{money(decimal(x["qty"])*decimal(x["price"]))}</td></tr>' for x in v["items"])
    rows += '<tr class="blank"><td>&nbsp;</td><td></td><td></td><td></td></tr>' * max(0, 7-len(v["items"]))
    agreement = agreement_page_html(doc,v,rev) if doc["type"] == "Contract" else ""
    return dedent(f'''
    <article class="sw-paper">
      <div class="sw-paper-heading"><span>{e(company.get("name","Stoneway Landscaping & Renovation"))}</span><strong>{TITLE[doc["type"]]}</strong></div>
      <div class="sw-paper-top"><div>{html_table(detail_rows(doc,v,rev))}
      <div class="sw-recipient">RECIPIENT</div>{html_table(recipient_rows(v),"recipient")}</div>
      {logo_html()}</div>
      <table class="sw-doc-table sw-items"><thead><tr><th>Descriptions</th><th>Qty</th><th>Price</th><th>Total</th></tr></thead><tbody>{rows}</tbody></table>
      <div class="sw-paper-summary"><div><b>Note to Client</b><div class="sw-note">{e(v.get("notes",""))}</div></div>{html_table(total_rows(v),"totals")}</div>
      <div class="sw-paper-foot"><div><div class="sw-blue-title">Company Details</div>{html_table(co,"foot")}</div><div><div class="sw-blue-title">Payment Details</div>{html_table(pay,"foot")}</div></div>
    </article>''').strip() + agreement


def pdf_bytes(doc, v, rev):
    if doc["type"]=="Quote" or ("workTasks" in v and doc["type"]=="Invoice"):
        return _quote_pdf(doc,v,rev)
    company = v.get("company") or {}
    buf = BytesIO()
    pdf = SimpleDocTemplate(buf, pagesize=letter, rightMargin=31, leftMargin=31, topMargin=28, bottomMargin=34,
                            title=f"{doc['number']} R{rev:02d}", author=company.get("name","Stoneway"))
    grouped="workTasks" in v
    if grouped:
        pdf=BaseDocTemplate(buf,pagesize=letter,title=f"{doc['number']} R{rev:02d}",author=company.get("name","Stoneway"))
        frame=Frame(31,QUOTE_BOTTOM,QUOTE_WIDTH,QUOTE_HEIGHT,leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0,id="commercial")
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
    logo=_pdf_logo()
    left=[tbl(detail_rows(doc,v,rev),[100,138]),Spacer(1,6),p("RECIPIENT",bold),Spacer(1,3),tbl(recipient_rows(v),[72,166])]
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
    if grouped:
        story=[]
        for index,planned in enumerate(_quote_layout(doc,v,rev)):
            if index:
                story.append(PageBreak())
            story.extend(planned["parts"])
    if doc["type"]=="Contract":
        story.append(PageBreak())
        details=v.get("contractDetails")
        term_heading=ParagraphStyle("TermHead",parent=normal,fontName="Helvetica-Bold",fontSize=15,leading=18,textColor=blue)
        term_title=ParagraphStyle("ClauseTitle",parent=normal,fontName="Helvetica-Bold",fontSize=10.5,leading=13,spaceAfter=2,textColor=blue)
        term_body=ParagraphStyle("ClauseText",parent=normal,fontSize=10,leading=13,spaceAfter=3)
        agreement_ref=f"{doc.get('projectCode') or '—'} | {doc['number']} · R{rev:02d}   |   Quote {doc.get('quoteNumber') or doc.get('sourceNumber') or '—'} / R{doc.get('sourceRevision',1):02d}"
        story += [p(company.get("name","Stoneway Landscaping & Renovation"),bold),Spacer(1,5),p("Terms and Conditions",term_heading),Spacer(1,5),p(agreement_ref,bold),p(f"{v.get('title','')} · {v.get('client','')}"),Spacer(1,6)]
        if not details:
            story.append(p("Terms and conditions were not recorded in this legacy revision. Create a new revision to add them.",term_body))
            # Preserve the historical signature layout without inserting new legal terms.
            story.append(Spacer(1,26))
            sign=Table([[p("Client signature / Date"),p("Company representative / Date")]],colWidths=[275,275])
            sign.setStyle(TableStyle([("LINEABOVE",(0,0),(-1,0),0.5,edge),("TOPPADDING",(0,0),(-1,-1),6)]))
            story.append(sign)
        else:
            story += [p(f"Planned start: {pretty_date(details.get('startDate'))}    |    Target completion: {pretty_date(v.get('completion'))}",bold),Spacer(1,9)]
            particulars=[]
            if details.get("projectType"):particulars.append(("Project type",details["projectType"]))
            if details.get("invoiceDays"):particulars.append(("Invoice payment period",f"Net {details['invoiceDays']} calendar days from receipt, subject to law"))
            if details.get("paymentSchedule"):particulars.append(("Payment schedule",details["paymentSchedule"]))
            if particulars:
                story.append(tbl(particulars,[148,402]))
                story.append(Spacer(1,9))
            for idx,term in enumerate(details.get("terms",[]),1):
                # Keep the clause heading with the initial text; long clauses can flow to a later page.
                h=ParagraphStyle(f"ClauseHead{idx}",parent=term_title,keepWithNext=True)
                story.extend([p(f"{idx}. {term['title']}",h),p(term["body"],term_body),Spacer(1,3)])
            if details.get("specialConditions"):
                h=ParagraphStyle("SpecialHeading",parent=term_title,keepWithNext=True)
                story += [p("Special conditions / project-specific details",h),p(details["specialConditions"],term_body),Spacer(1,5)]
            def signature_block(label,name,role):
                rows=[[p(label,white)],[p(name or "Printed name: ____________________",bold)],[p(role)],[p("Signature",normal)],[p("Date",normal)]]
                block=Table(rows,colWidths=[262],rowHeights=[21,None,None,48,30],hAlign="LEFT")
                block.setStyle(TableStyle([("BACKGROUND",(0,0),(0,0),blue),("BOX",(0,0),(-1,-1),.55,edge),
                    ("LINEABOVE",(0,3),(0,3),.5,edge),("LINEABOVE",(0,4),(0,4),.5,edge),
                    ("LEFTPADDING",(0,0),(-1,-1),8),("RIGHTPADDING",(0,0),(-1,-1),8),
                    ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
                    ("VALIGN",(0,3),(0,4),"BOTTOM")]))
                return block
            sign=Table([[signature_block("CLIENT",details.get("clientSignatory") or v.get("client"),"Client / authorized signatory"),signature_block("COMPANY",details.get("companySignatory"),details.get("companyTitle") or "Authorized representative")]],colWidths=[275,275])
            sign.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),0),("RIGHTPADDING",(0,0),(-1,-1),0),("TOPPADDING",(0,0),(-1,-1),0),("BOTTOMPADDING",(0,0),(-1,-1),0)]))
            story.append(KeepTogether([Spacer(1,5),p("Agreement and acceptance",term_title),p("The parties acknowledge the commercial schedule, referenced quotation revision and terms and conditions forming this agreement. Sign below to indicate acceptance.",term_body),Spacer(1,7),sign]))
    def document_footer(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(edge);canvas.setLineWidth(.35);canvas.line(31,24,581,24)
        canvas.setFont("Helvetica",8);canvas.setFillColor(edge)
        canvas.drawString(31,13,f"{doc.get('projectCode') or '—'} | {doc['number']} | R{rev:02d} | {TITLE[doc['type']]}")
        canvas.drawRightString(581,13,f"Page {document.page}")
        canvas.restoreState()
    if grouped:
        pdf.addPageTemplates([PageTemplate(id="work",frames=[frame],onPage=document_footer)])
        pdf.build(story)
    else:
        pdf.build(story,onFirstPage=document_footer,onLaterPages=document_footer)
    return buf.getvalue()
