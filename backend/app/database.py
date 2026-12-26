"""The database: connection + tables.

WHY SQLAlchemy: we describe each table as a Python class. The same code then
works on SQLite (your laptop) and PostgreSQL (production).
"""
import secrets
from datetime import date

from sqlalchemy import JSON, ForeignKey, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

from . import config

_args = {"check_same_thread": False} if config.DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(config.DATABASE_URL, connect_args=_args)
Session = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class Supplier(Base):
    """The small business that uses Dues45. The demo has exactly one."""
    __tablename__ = "supplier"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    udyam_number: Mapped[str]
    size: Mapped[str]                 # micro | small | medium
    is_trader: Mapped[bool]           # traders do not get the MSME payment protection
    upi_id: Mapped[str]
    bank_details: Mapped[str]


class Buyer(Base):
    """A customer who owes money."""
    __tablename__ = "buyer"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    gstin: Mapped[str] = mapped_column(String(15), unique=True)
    industry: Mapped[str]
    is_company: Mapped[bool]          # companies must also file form MSME-1
    phone: Mapped[str]
    email: Mapped[str]
    language: Mapped[str]             # en | hi
    invoices: Mapped[list["Invoice"]] = relationship(back_populates="buyer")


class GstFiling(Base):
    """One monthly GST return of a buyer, and how many days late it was filed."""
    __tablename__ = "gst_filing"
    id: Mapped[int] = mapped_column(primary_key=True)
    buyer_id: Mapped[int] = mapped_column(ForeignKey("buyer.id"), index=True)
    due_on: Mapped[date]
    days_late: Mapped[int]


class Invoice(Base):
    __tablename__ = "invoice"
    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(unique=True)
    buyer_id: Mapped[int] = mapped_column(ForeignKey("buyer.id"), index=True)
    accepted_on: Mapped[date]         # day the buyer accepted the goods = day 0
    amount: Mapped[float]             # what the buyer pays, GST included
    taxable_value: Mapped[float]      # without GST; this is the buyer's expense
    written_agreement: Mapped[bool]
    agreed_days: Mapped[int]
    deadline: Mapped[date]            # calculated in legal.py
    disputed: Mapped[bool] = mapped_column(default=False)
    paid_on: Mapped[date | None]
    # Calculated by step 2
    risk: Mapped[float | None]
    reasons: Mapped[list] = mapped_column(JSON, default=list)
    # Used by step 4
    pay_token: Mapped[str] = mapped_column(default=lambda: secrets.token_urlsafe(16), unique=True)
    discount_until: Mapped[date | None]
    buyer: Mapped[Buyer] = relationship(back_populates="invoices")
    payments: Mapped[list["Payment"]] = relationship(back_populates="invoice")
    actions: Mapped[list["Action"]] = relationship(back_populates="invoice")


class Payment(Base):
    """Money received. event_id is unique, so the same event can't count twice."""
    __tablename__ = "payment"
    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoice.id"), index=True)
    event_id: Mapped[str] = mapped_column(unique=True)
    amount: Mapped[float]
    received_on: Mapped[date]
    invoice: Mapped[Invoice] = relationship(back_populates="payments")


class Action(Base):
    """One follow-up message. Status: waiting | sent | failed | rejected | cancelled."""
    __tablename__ = "action"
    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoice.id"), index=True)
    step: Mapped[str]                 # pay_link | nudge | tax_note | recourse
    channel: Mapped[str]
    message: Mapped[str]
    status: Mapped[str]
    created_on: Mapped[date]
    decided_on: Mapped[date | None]
    note: Mapped[str] = mapped_column(default="")
    invoice: Mapped[Invoice] = relationship(back_populates="actions")


class Setting(Base):
    """Small key/value table. Holds the demo calendar date."""
    __tablename__ = "setting"
    key: Mapped[str] = mapped_column(primary_key=True)
    value: Mapped[str]


class DemoFuture(Base):
    """DEMO ONLY: the day each open invoice will be paid when time is advanced.
    The model and the dashboard never read this table."""
    __tablename__ = "demo_future"
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoice.id"), primary_key=True)
    pays_on: Mapped[date]


def today(db) -> date:
    """The demo calendar in demo mode, the real date otherwise."""
    if not config.DEMO_MODE:
        return date.today()
    row = db.get(Setting, "today")
    return date.fromisoformat(row.value) if row else config.DEMO_START
