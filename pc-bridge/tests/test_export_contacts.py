import csv

import export_unsaved_contacts as ex

CHATS = [
    {"name": "+263 71 220 2987", "wa_name": "+263 71 220 2987", "last_text": "Can u send mapics acho e2 bedroom BnB",
     "last_at": "2026-12-01T14:00:00+02:00"},
    {"name": "Linkwa", "wa_name": "Linkwa", "last_text": "Welcome", "last_at": "2026-12-01T14:00:00+02:00"},
    {"name": "+248 2 580 321", "wa_name": "+248 2 580 321", "last_text": "wallet", "last_at": "2026-12-01T13:43:00+02:00"},
    {"name": "CIVIL AND WATER ENGINEERING SOCIAL GROUP", "wa_name": None, "last_text": "@", "last_at": None},
    {"name": "+263 71 220 2987", "wa_name": "+263 71 220 2987", "last_text": "older copy", "last_at": "2026-11-01"},
    {"name": "+263 77 104 8177", "wa_name": "+263 77 104 8177", "last_text": None, "last_at": "2026-12-01T11:39:00+02:00"},
]


def test_only_unsaved_numbers_once_each():
    got = ex.unsaved_contacts(CHATS, "KCER Guest")
    assert [c["phone"] for c in got] == ["+263712202987", "+2482580321", "+263771048177"]
    assert got[0]["name"] == "KCER Guest 2987"
    assert got[0]["note"] == "WhatsApp 2026-12-01: Can u send mapics acho e2 bedroom BnB"
    assert got[2]["note"] == "WhatsApp 2026-12-01"


def test_zw_only():
    assert [c["phone"] for c in ex.unsaved_contacts(CHATS, "G", zw_only=True)] == ["+263712202987", "+263771048177"]


def test_csv_and_vcf(tmp_path):
    contacts = ex.unsaved_contacts(CHATS, "KCER Guest", zw_only=True)
    ex.write_csv(contacts, tmp_path / "c.csv", "KarlCon Guests")
    rows = list(csv.DictReader(open(tmp_path / "c.csv", encoding="utf-8-sig")))
    assert rows[0]["First Name"] == "KCER Guest 2987"
    assert rows[0]["Phone 1 - Value"] == "+263712202987"
    assert rows[0]["Labels"] == "* myContacts ::: KarlCon Guests"
    ex.write_vcf(contacts, tmp_path / "c.vcf", "KarlCon Guests")
    vcf = (tmp_path / "c.vcf").read_text(encoding="utf-8")
    assert vcf.count("BEGIN:VCARD") == 2
    assert "TEL;TYPE=CELL:+263712202987" in vcf
    assert "FN:KCER Guest 2987" in vcf


def test_read_whatsapp_chats_uses_the_saved_login(monkeypatch):
    import sys
    import types
    closed = []
    fake = types.SimpleNamespace(
        launch_page=lambda headless: (types.SimpleNamespace(stop=lambda: closed.append("pw")),
                                      types.SimpleNamespace(close=lambda: closed.append("ctx")), "page"),
        get_all_chat_rows=lambda page: [{"name": "+263 71 220 2987", "preview": "pics?"}, {"name": "Mum", "preview": "hi"}],
    )
    monkeypatch.setitem(sys.modules, "wa_bridge", fake)
    chats = ex.read_whatsapp_chats()
    assert closed == ["ctx", "pw"]
    assert [c["phone"] for c in ex.unsaved_contacts(chats, "KCER Guest")] == ["+263712202987"]
