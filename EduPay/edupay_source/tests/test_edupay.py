import pytest

from edupay import EduPayError, EduPayStore, parse_amount


@pytest.fixture

def store(tmp_path):
    database = EduPayStore(tmp_path / "test.sqlite3")
    database.initialize()
    return database


def test_parse_amount_uses_kopecks():
    assert parse_amount("12500.50") == 1_250_050
    assert parse_amount("12500,50") == 1_250_050


@pytest.mark.parametrize("value", ["0", "-5", "abc", "10.123"])
def test_parse_amount_rejects_invalid_values(value):
    with pytest.raises(EduPayError):
        parse_amount(value)


def test_partial_and_full_payment_flow(store):
    student_id = store.add_student("Иванов Иван", "ivanov@example.test")
    invoice_id = store.create_invoice(student_id, "Обучение, семестр 1", parse_amount("45000.00"))

    store.record_payment(invoice_id, parse_amount("15000"), "TX-001", "2026-12-01")
    partial = store.list_invoices()[0]
    assert partial["status"] == "partial"
    assert partial["balance_kopecks"] == parse_amount("30000")

    store.record_payment(invoice_id, parse_amount("30000"), "TX-002", "2026-12-05")
    paid = store.list_invoices()[0]
    assert paid["status"] == "paid"
    assert paid["balance_kopecks"] == 0


def test_overpayment_is_rejected(store):
    student_id = store.add_student("Петров Петр")
    invoice_id = store.create_invoice(student_id, "Учебный курс", parse_amount("1000"))
    with pytest.raises(EduPayError, match="превышает остаток"):
        store.record_payment(invoice_id, parse_amount("1000.01"), "TX-OVER")


def test_duplicate_payment_reference_is_rejected(store):
    student_id = store.add_student("Сидорова Анна")
    invoice_id = store.create_invoice(student_id, "Учебный курс", parse_amount("2000"))
    store.record_payment(invoice_id, parse_amount("500"), "TX-SAME")
    with pytest.raises(EduPayError, match="уже зарегистрирован"):
        store.record_payment(invoice_id, parse_amount("500"), "TX-SAME")


def test_unknown_student_is_rejected(store):
    with pytest.raises(EduPayError, match="не найден"):
        store.create_invoice(999, "Несуществующее начисление", parse_amount("100"))
