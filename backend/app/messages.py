"""The words we send, in English and Hindi.

Tone rule: each step is firmer than the last, but always polite and factual.
Legal text appears only when the supplier is covered by the MSME law.
"""
from datetime import date

from . import config


def rupees(x: float) -> str:
    """Indian grouping: 1234567 -> ₹12,34,567"""
    s = str(int(round(x)))
    head, tail = s[:-3], s[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return "₹" + ",".join(groups + [tail])


def day(d: date) -> str:
    return f"{d.day} {d:%b %Y}"


def tax_section(accepted_on: date) -> str:
    """The Income-tax Act 2025 replaced the 1961 Act from 1 April 2026."""
    if accepted_on >= date(2026, 4, 1):
        return "section 37(2)(g) of the Income-tax Act, 2025"
    return "section 43B(h) of the Income-tax Act, 1961"


def pay_url(invoice) -> str:
    return f"{config.PUBLIC_URL}/#/pay/{invoice.pay_token}"


def write_message(step: str, invoice, cost: dict, supplier, covered: bool) -> str:
    hindi = invoice.buyer.language == "hi"
    v = dict(
        buyer=invoice.buyer.name, supplier=supplier.name, number=invoice.number,
        amount=rupees(invoice.amount), deadline=day(invoice.deadline), url=pay_url(invoice),
        rate=f"{cost['interest_rate']:g}", interest30=rupees(cost["interest_if_30_days_late"]),
        interest=rupees(cost["interest_so_far"]), late=-cost["days_left"],
        deduction=rupees(cost["deduction_at_stake"]), tax=rupees(cost["tax_brought_forward"]),
        safe=day(cost["deduction_safe_until"]), section=tax_section(invoice.accepted_on),
        taxrate=f"{config.BUYER_TAX_RATE:.0%}",
        discount=f"{config.EARLY_PAY_DISCOUNT:.0%}",
        discount_until=day(invoice.discount_until) if invoice.discount_until else "",
    )
    key = step
    if step in ("tax_note", "recourse") and not covered:
        key += "_plain"                       # legal text is switched off
    text = (HINDI if hindi else ENGLISH)[key]
    if step == "pay_link" and invoice.discount_until:
        text += (HINDI if hindi else ENGLISH)["discount"]
    if step == "recourse" and covered and cost["deduction_moved"]:
        text += (HINDI if hindi else ENGLISH)["deduction_moved"]
    return text.format(**v)


ENGLISH = {
    "pay_link": "Hello {buyer}, thank you for your order. Invoice {number} for {amount} is due by "
                "{deadline}. You can pay here: {url}",
    "discount": "\nPay by {discount_until} and take {discount} off.",
    "nudge": "Hello {buyer}, a friendly reminder that invoice {number} for {amount} is due by "
             "{deadline}. Pay in one tap: {url}\nIf something is wrong with the bill, just reply and "
             "we will fix it.",
    "tax_note": "Dear {buyer} finance team,\n\nInvoice {number} for {amount} is due by {deadline}, the "
                "limit under section 15 of the MSMED Act. We are writing early so that it does not "
                "cost you extra:\n\n"
                "1. Interest starts the next day at {rate}% a year, compounded monthly. "
                "One month late is about {interest30}, and it is not tax deductible.\n"
                "2. If the bill is still unpaid after {safe}, your deduction of {deduction} moves to the "
                "year you pay ({section}). At a {taxrate} tax rate, about {tax} of tax falls due a "
                "year earlier.\n\n"
                "Pay here to avoid both: {url}\n\nPlease confirm the tax effect with your adviser.\n{supplier}",
    "tax_note_plain": "Dear {buyer} finance team,\n\nInvoice {number} for {amount} is due by {deadline}. "
                      "Please schedule the payment: {url}\n\n{supplier}",
    "recourse": "Dear {buyer},\n\nInvoice {number} for {amount} was due by {deadline} and is {late} days "
                "late. Interest under section 16 of the MSMED Act is {interest} so far. A statement is "
                "ready.\n\nWe would like to settle this directly with you. If we do not hear back in 7 "
                "days, we may file a claim on the MSME ODR portal.\n\nPay here: {url}\n{supplier}",
    "deduction_moved": "\n\nNote: the deduction of {deduction} has already moved to the year you pay.",
    "recourse_plain": "Dear {buyer},\n\nInvoice {number} for {amount} was due by {deadline} and is {late} "
                      "days late. Please pay within 7 days or call us to agree a date.\n\n"
                      "Pay here: {url}\n{supplier}",
}

HINDI = {
    "pay_link": "नमस्ते {buyer}, आपके ऑर्डर के लिए धन्यवाद। बिल {number}, राशि {amount}, की अंतिम तारीख "
                "{deadline} है। यहाँ भुगतान करें: {url}",
    "discount": "\n{discount_until} तक भुगतान करें और {discount} की छूट पाएँ।",
    "nudge": "नमस्ते {buyer}, याद दिलाना था कि बिल {number}, राशि {amount}, की अंतिम तारीख {deadline} है। "
             "एक टैप में भुगतान करें: {url}\nबिल में कोई गड़बड़ी हो तो जवाब दें, हम ठीक कर देंगे।",
    "tax_note": "{buyer} की फ़ाइनेंस टीम को नमस्ते,\n\nबिल {number}, राशि {amount}, का भुगतान {deadline} तक "
                "करना है। यह MSMED अधिनियम की धारा 15 की समय-सीमा है। देरी होने पर:\n\n"
                "1. अगले दिन से {rate}% सालाना ब्याज लगेगा, जो हर महीने जुड़ता है। एक महीने की देरी पर "
                "लगभग {interest30}। इस ब्याज पर टैक्स छूट नहीं मिलती।\n"
                "2. {safe} के बाद भी बिल बकाया रहा, तो {deduction} की टैक्स कटौती भुगतान वाले साल में "
                "चली जाएगी ({section})। {taxrate} टैक्स दर पर लगभग {tax} टैक्स एक साल पहले देना होगा।\n\n"
                "दोनों से बचने के लिए यहाँ भुगतान करें: {url}\n\nटैक्स का असर अपने सलाहकार से ज़रूर जाँच लें।\n{supplier}",
    "tax_note_plain": "{buyer} की फ़ाइनेंस टीम को नमस्ते,\n\nबिल {number}, राशि {amount}, की अंतिम तारीख "
                      "{deadline} है। कृपया भुगतान करें: {url}\n\n{supplier}",
    "recourse": "{buyer} को नमस्ते,\n\nबिल {number}, राशि {amount}, की अंतिम तारीख {deadline} थी और अब "
                "{late} दिन की देरी हो चुकी है। MSMED अधिनियम की धारा 16 के तहत अब तक का ब्याज {interest} है।\n\n"
                "हम आपसे सीधे बात करके इसे सुलझाना चाहते हैं। 7 दिन में जवाब न मिलने पर हम MSME ODR पोर्टल पर "
                "दावा दर्ज कर सकते हैं।\n\nयहाँ भुगतान करें: {url}\n{supplier}",
    "deduction_moved": "\n\nध्यान दें: {deduction} की टैक्स कटौती अब भुगतान वाले साल में जा चुकी है।",
    "recourse_plain": "{buyer} को नमस्ते,\n\nबिल {number}, राशि {amount}, की अंतिम तारीख {deadline} थी और अब "
                      "{late} दिन की देरी हो चुकी है। कृपया 7 दिन में भुगतान करें या हमें फ़ोन करें।\n\n"
                      "यहाँ भुगतान करें: {url}\n{supplier}",
}
