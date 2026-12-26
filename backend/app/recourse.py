"""The recourse pack: an interest statement + the facts needed to file a claim (PDF)."""
import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from xml.sax.saxutils import escape

from . import legal
from .messages import day, rupees, tax_section
from .step4_collect import balance


def _rs(x):  # the built-in PDF font has no rupee sign
    return rupees(x).replace("₹", "Rs. ")


def recourse_pdf(invoice, supplier, today) -> bytes:
    cost, buyer, S = legal.buyer_cost(invoice, today), invoice.buyer, getSampleStyleSheet()
    P = lambda text, style="BodyText": Paragraph(text, S[style])
    safe = lambda t: P(escape(str(t)))

    def table(rows):
        t = Table([[safe(a), safe(b)] for a, b in rows], colWidths=[190, 290])
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#A0C4C4")),
                               ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E8F6F6")),
                               ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        return t

    principal = balance(invoice, today)
    interest = legal.statutory_interest(principal, invoice.deadline, today)
    story = [
        P("Interest statement and claim draft", "Title"),
        P(f"Prepared on {day(today)}. DRAFT: check every figure with your CA or lawyer before use."),
        Spacer(1, 10), P("Parties", "Heading2"),
        table([("Supplier", supplier.name), ("Udyam number", supplier.udyam_number),
               ("Supplier size", supplier.size), ("Buyer", buyer.name), ("Buyer GSTIN", buyer.gstin)]),
        P("Bill", "Heading2"),
        table([("Invoice", invoice.number), ("Goods accepted on", day(invoice.accepted_on)),
               ("Written agreement", f"Yes, {invoice.agreed_days} days" if invoice.written_agreement else "No"),
               ("Days allowed (section 15)", cost["allowed_days"]), ("Payment deadline", day(invoice.deadline)),
               ("Days late", max(0, -cost["days_left"]))]),
        P("Amount claimed", "Heading2"),
        table([("Unpaid bill amount", _rs(principal)),
               ("Interest rate (section 16)", f"3 x Bank Rate, now {cost['interest_rate']}% a year, compounded monthly"),
               ("Interest to date", _rs(interest)), ("Total", _rs(principal + interest))]),
        P("Effect on the buyer's tax", "Heading2"),
        P(f"Expense affected: {_rs(cost['deduction_at_stake'])}, under {tax_section(invoice.accepted_on)}. "
          + ("The deduction has moved to the year of payment." if cost["deduction_moved"] else
             f"If unpaid after {day(cost['deduction_safe_until'])}, it moves to the year of payment.")),
        P("How to file", "Heading2"),
        P("1. Go to odr.msme.gov.in and log in with your Udyam number.<br/>"
          "2. Enter the buyer, invoice and amounts shown above.<br/>"
          "3. Attach the invoice, purchase order, delivery proof and this statement.<br/>"
          "New cases are filed on the ODR portal. The older Samadhaan site only handles cases already pending there."),
    ]
    out = io.BytesIO()
    SimpleDocTemplate(out, pagesize=A4, title=f"Claim draft {invoice.number}").build(story)
    return out.getvalue()
