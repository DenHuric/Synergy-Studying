#!/usr/bin/env python3
"""EduPay: educational prototype for tracking education-service invoices and payments.

The program does not process bank cards or connect to a real payment provider.
All payment records are entered manually for demonstration purposes.
"""

from __future__ import annotations

import argparse
import re
import sqlite3
import sys
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any


class EduPayError(Exception):
    """An expected application-level error suitable for displaying to a user."""


def parse_amount(value: str) -> int:
    """Convert a decimal RUB amount to integer kopecks without using float."""
    normalized = value.strip().replace(" ", "").replace(",", ".")
    try:
        amount = Decimal(normalized)
    except InvalidOperation as exc:
        raise EduPayError("Сумма должна быть числом, например 12500.00") from exc
    if not amount.is_finite() or amount <= 0:
        raise EduPayError("Сумма должна быть положительным числом")
    quantized = amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if quantized != amount:
        raise EduPayError("Сумма не может содержать более двух знаков после запятой")
    return int(quantized * 100)


def format_amount(kopecks: int) -> str:
    rubles, remainder = divmod(int(kopecks), 100)
    return f"{rubles:,}".replace(",", " ") + f".{remainder:02d} руб."


def validate_date(value: str | None, field_name: str) -> str | None:
    if value is None or value == "":
        return None
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError as exc:
        raise EduPayError(f"Поле «{field_name}»: используйте формат ГГГГ-ММ-ДД") from exc
    return value


class EduPayStore:
    """SQLite persistence layer for students, invoices, and payment records."""

    def __init__(self, db_path: str | Path = "edupay.sqlite3") -> None:
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS students (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    full_name TEXT NOT NULL CHECK(length(trim(full_name)) > 0),
                    email TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS invoices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    description TEXT NOT NULL CHECK(length(trim(description)) > 0),
                    amount_kopecks INTEGER NOT NULL CHECK(amount_kopecks > 0),
                    currency TEXT NOT NULL DEFAULT 'RUB' CHECK(currency = 'RUB'),
                    due_date TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE RESTRICT
                );

                CREATE TABLE IF NOT EXISTS payments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    invoice_id INTEGER NOT NULL,
                    amount_kopecks INTEGER NOT NULL CHECK(amount_kopecks > 0),
                    reference TEXT NOT NULL UNIQUE,
                    payment_date TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(invoice_id) REFERENCES invoices(id) ON DELETE RESTRICT
                );

                CREATE INDEX IF NOT EXISTS idx_invoices_student_id
                    ON invoices(student_id);
                CREATE INDEX IF NOT EXISTS idx_payments_invoice_id
                    ON payments(invoice_id);
                """
            )

    def add_student(self, full_name: str, email: str | None = None) -> int:
        name = full_name.strip()
        if not name:
            raise EduPayError("Укажите ФИО плательщика")
        clean_email = email.strip() if email else None
        if clean_email and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", clean_email):
            raise EduPayError("Укажите корректный адрес электронной почты")
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO students(full_name, email) VALUES (?, ?)",
                (name, clean_email),
            )
            return int(cursor.lastrowid)

    def create_invoice(
        self,
        student_id: int,
        description: str,
        amount_kopecks: int,
        due_date: str | None = None,
    ) -> int:
        if amount_kopecks <= 0:
            raise EduPayError("Сумма начисления должна быть положительной")
        details = description.strip()
        if not details:
            raise EduPayError("Укажите назначение начисления")
        due_date = validate_date(due_date, "срок оплаты")
        with self._connect() as connection:
            student = connection.execute(
                "SELECT id FROM students WHERE id = ?", (student_id,)
            ).fetchone()
            if student is None:
                raise EduPayError(f"Плательщик с ID {student_id} не найден")
            cursor = connection.execute(
                """INSERT INTO invoices(student_id, description, amount_kopecks, due_date)
                   VALUES (?, ?, ?, ?)""",
                (student_id, details, amount_kopecks, due_date),
            )
            return int(cursor.lastrowid)

    def record_payment(
        self,
        invoice_id: int,
        amount_kopecks: int,
        reference: str,
        payment_date: str | None = None,
    ) -> int:
        if amount_kopecks <= 0:
            raise EduPayError("Сумма платежа должна быть положительной")
        clean_reference = reference.strip()
        if not clean_reference:
            raise EduPayError("Укажите уникальный номер/идентификатор платежа")
        payment_date = validate_date(payment_date, "дата платежа") or date.today().isoformat()

        # BEGIN IMMEDIATE prevents two concurrent writers from both spending
        # the same outstanding balance in this prototype.
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            invoice = connection.execute(
                """SELECT i.amount_kopecks,
                          COALESCE(SUM(p.amount_kopecks), 0) AS paid_kopecks
                   FROM invoices i
                   LEFT JOIN payments p ON p.invoice_id = i.id
                   WHERE i.id = ?
                   GROUP BY i.id""",
                (invoice_id,),
            ).fetchone()
            if invoice is None:
                raise EduPayError(f"Начисление с ID {invoice_id} не найдено")
            balance = int(invoice["amount_kopecks"]) - int(invoice["paid_kopecks"])
            if amount_kopecks > balance:
                raise EduPayError(
                    f"Платеж превышает остаток задолженности: {format_amount(balance)}"
                )
            cursor = connection.execute(
                """INSERT INTO payments(invoice_id, amount_kopecks, reference, payment_date)
                   VALUES (?, ?, ?, ?)""",
                (invoice_id, amount_kopecks, clean_reference, payment_date),
            )
            connection.commit()
            return int(cursor.lastrowid)
        except sqlite3.IntegrityError as exc:
            connection.rollback()
            if "payments.reference" in str(exc) or "UNIQUE constraint failed" in str(exc):
                raise EduPayError("Такой идентификатор платежа уже зарегистрирован") from exc
            raise EduPayError("Не удалось сохранить операцию: проверьте связанные данные") from exc
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def list_invoices(self, status: str = "all") -> list[dict[str, Any]]:
        if status not in {"all", "unpaid", "partial", "paid"}:
            raise EduPayError("Неизвестный статус. Допустимо: all, unpaid, partial, paid")
        with self._connect() as connection:
            rows = connection.execute(
                """SELECT i.id, i.student_id, s.full_name, i.description,
                          i.amount_kopecks, i.due_date,
                          COALESCE(SUM(p.amount_kopecks), 0) AS paid_kopecks
                   FROM invoices i
                   JOIN students s ON s.id = i.student_id
                   LEFT JOIN payments p ON p.invoice_id = i.id
                   GROUP BY i.id
                   ORDER BY i.id"""
            ).fetchall()
        result: list[dict[str, Any]] = []
        for row in rows:
            total = int(row["amount_kopecks"])
            paid = int(row["paid_kopecks"])
            invoice_status = "paid" if paid == total else "partial" if paid else "unpaid"
            if status != "all" and invoice_status != status:
                continue
            result.append(
                {
                    "id": int(row["id"]),
                    "student_id": int(row["student_id"]),
                    "student": str(row["full_name"]),
                    "description": str(row["description"]),
                    "total_kopecks": total,
                    "paid_kopecks": paid,
                    "balance_kopecks": total - paid,
                    "due_date": row["due_date"],
                    "status": invoice_status,
                }
            )
        return result

    def summary(self) -> dict[str, int]:
        with self._connect() as connection:
            row = connection.execute(
                """SELECT COUNT(*) AS invoice_count,
                          COALESCE(SUM(amount_kopecks), 0) AS charged_kopecks
                   FROM invoices"""
            ).fetchone()
            paid = connection.execute(
                "SELECT COALESCE(SUM(amount_kopecks), 0) FROM payments"
            ).fetchone()[0]
        charged = int(row["charged_kopecks"])
        paid_total = int(paid)
        return {
            "invoice_count": int(row["invoice_count"]),
            "charged_kopecks": charged,
            "paid_kopecks": paid_total,
            "balance_kopecks": charged - paid_total,
        }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="EduPay — учебный прототип учёта начислений и платежей за обучение."
    )
    parser.add_argument(
        "--db", default="edupay.sqlite3", help="путь к файлу базы SQLite (по умолчанию edupay.sqlite3)"
    )
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("init", help="создать таблицы базы данных")

    student = commands.add_parser("add-student", help="добавить плательщика")
    student.add_argument("--name", required=True, help="ФИО плательщика")
    student.add_argument("--email", help="электронная почта (необязательно)")

    invoice = commands.add_parser("create-invoice", help="создать начисление")
    invoice.add_argument("--student-id", required=True, type=int)
    invoice.add_argument("--description", required=True)
    invoice.add_argument("--amount", required=True, help="сумма в рублях, например 45000.00")
    invoice.add_argument("--due-date", help="срок оплаты в формате ГГГГ-ММ-ДД")

    payment = commands.add_parser("pay", help="зарегистрировать учебный/тестовый платеж")
    payment.add_argument("--invoice-id", required=True, type=int)
    payment.add_argument("--amount", required=True, help="сумма в рублях")
    payment.add_argument("--reference", required=True, help="уникальный ID операции")
    payment.add_argument("--date", help="дата платежа в формате ГГГГ-ММ-ДД")

    invoices = commands.add_parser("invoices", help="показать начисления")
    invoices.add_argument("--status", choices=["all", "unpaid", "partial", "paid"], default="all")

    commands.add_parser("summary", help="показать сводку по начислениям и оплатам")
    return parser


def print_invoices(items: list[dict[str, Any]]) -> None:
    if not items:
        print("Начисления не найдены.")
        return
    print(f"{'ID':<4} {'Плательщик':<26} {'Назначение':<28} {'Начислено':>15} {'Оплачено':>15} {'Остаток':>15}  Статус")
    print("-" * 125)
    for item in items:
        print(
            f"{item['id']:<4} {item['student'][:25]:<26} "
            f"{item['description'][:27]:<28} "
            f"{format_amount(item['total_kopecks']):>15} "
            f"{format_amount(item['paid_kopecks']):>15} "
            f"{format_amount(item['balance_kopecks']):>15}  {item['status']}"
        )


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    store = EduPayStore(args.db)
    try:
        store.initialize()
        if args.command == "init":
            print(f"База данных готова: {args.db}")
        elif args.command == "add-student":
            student_id = store.add_student(args.name, args.email)
            print(f"Плательщик добавлен. ID: {student_id}")
        elif args.command == "create-invoice":
            invoice_id = store.create_invoice(
                args.student_id, args.description, parse_amount(args.amount), args.due_date
            )
            print(f"Начисление создано. ID: {invoice_id}")
        elif args.command == "pay":
            payment_id = store.record_payment(
                args.invoice_id, parse_amount(args.amount), args.reference, args.date
            )
            print(f"Платеж зарегистрирован. ID операции: {payment_id}")
        elif args.command == "invoices":
            print_invoices(store.list_invoices(args.status))
        elif args.command == "summary":
            report = store.summary()
            print(f"Количество начислений: {report['invoice_count']}")
            print(f"Всего начислено:       {format_amount(report['charged_kopecks'])}")
            print(f"Всего оплачено:        {format_amount(report['paid_kopecks'])}")
            print(f"Остаток к оплате:      {format_amount(report['balance_kopecks'])}")
        return 0
    except EduPayError as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 2
    except sqlite3.Error as exc:
        print(f"Ошибка базы данных: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
