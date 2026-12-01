"""export_unsaved_contacts.py — every WhatsApp chat from a number you haven't
saved, as a contacts file your phone can import.

The bridge already copies every WhatsApp chat to the Karlon server; chats
WhatsApp shows by number (+263 71 220 2987) rather than by name are the
unsaved ones. This reads them from the server and writes two files:

  unsaved_contacts.csv   Google Contacts format (contacts.google.com > Import)
  unsaved_contacts.vcf   vCard: open it on the phone, or Contacts > Import

Each contact is named "<prefix> <last 4 digits>" (e.g. "KCER Guest 2987"),
labelled "KarlCon Guests", with the last message and its date in the notes so
you can rename them later. Group chats and saved contacts are left out.

  python export_unsaved_contacts.py                  # all unsaved numbers
  python export_unsaved_contacts.py --zw-only        # only +263 numbers
  python export_unsaved_contacts.py --from-whatsapp  # read WhatsApp itself (stop Karlon first)
  python export_unsaved_contacts.py --prefix "Client" --label "Clients" --out C:\\Users\\me\\Desktop
"""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

from karlon_client import HTTP_TIMEOUT, get_session
from local_config import KARLON_URL

_PHONE_RE = re.compile(r"^\+\d[\d\s\-().]{6,}$")   # same test wa_bridge uses


def phone_of(chat: dict) -> str | None:
    """'+263712202987' for an unsaved-number chat, else None."""
    for name in (chat.get("wa_name"), chat.get("name")):
        name = (name or "").strip()
        if _PHONE_RE.match(name):
            return "+" + re.sub(r"\D", "", name)
    return None


def unsaved_contacts(chats: list[dict], prefix: str, zw_only: bool = False) -> list[dict]:
    """One entry per unsaved number, newest chat first, no duplicates."""
    out, seen = [], set()
    for chat in chats:
        phone = phone_of(chat)
        if not phone or phone in seen or (zw_only and not phone.startswith("+263")):
            continue
        seen.add(phone)
        last = " ".join((chat.get("last_text") or "").split())[:120]
        when = (chat.get("last_at") or "")[:10]
        note = f"WhatsApp {when}: {last}" if last else f"WhatsApp {when}".strip()
        out.append({"name": f"{prefix} {phone[-4:]}", "phone": phone, "note": note})
    return out


def write_csv(contacts: list[dict], path: Path, label: str) -> None:
    """Google Contacts CSV ("* myContacts" puts them under Contacts, not only Other contacts)."""
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["First Name", "Last Name", "Labels", "Notes", "Phone 1 - Label", "Phone 1 - Value"])
        for c in contacts:
            w.writerow([c["name"], "", f"* myContacts ::: {label}", c["note"], "Mobile", c["phone"]])


def _vcf_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("\n", "\\n").replace(",", "\\,").replace(";", "\\;")


def write_vcf(contacts: list[dict], path: Path, label: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        for c in contacts:
            f.write("BEGIN:VCARD\r\nVERSION:3.0\r\n")
            f.write(f"N:;{_vcf_escape(c['name'])};;;\r\nFN:{_vcf_escape(c['name'])}\r\n")
            f.write(f"TEL;TYPE=CELL:{c['phone']}\r\n")
            f.write(f"CATEGORIES:{_vcf_escape(label)}\r\n")
            if c["note"]:
                f.write(f"NOTE:{_vcf_escape(c['note'])}\r\n")
            f.write("END:VCARD\r\n")


def fetch_chats() -> list[dict]:
    r = get_session().get(f"{KARLON_URL}/api/chats", timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    return r.json()


def read_whatsapp_chats() -> list[dict]:
    """Every chat in WhatsApp's own sidebar, read with the bridge's saved
    WhatsApp login (no QR). Karlon must be stopped: one browser at a time can
    use that login."""
    import wa_bridge   # heavy (Playwright); only needed here

    pw, ctx, page = wa_bridge.launch_page(headless=True)
    try:
        rows = wa_bridge.get_all_chat_rows(page)
    finally:
        try:
            ctx.close()
        finally:
            pw.stop()
    return [{"name": r.get("name"), "wa_name": r.get("name"), "last_text": r.get("preview"), "last_at": ""}
            for r in rows]


def main() -> None:
    ap = argparse.ArgumentParser(description="Save unsaved WhatsApp numbers as a contacts file.")
    ap.add_argument("--prefix", default="KCER Guest", help='name before the last 4 digits (default "KCER Guest")')
    ap.add_argument("--label", default="KarlCon Guests", help='contact group/label (default "KarlCon Guests")')
    ap.add_argument("--zw-only", action="store_true", help="only Zimbabwe (+263) numbers")
    ap.add_argument("--out", default=".", help="folder for the two files (default: this folder)")
    ap.add_argument("--from-whatsapp", action="store_true",
                    help="read the chats from WhatsApp itself instead of the Karlon server (stop Karlon first)")
    args = ap.parse_args()

    chats = read_whatsapp_chats() if args.from_whatsapp else fetch_chats()
    contacts = unsaved_contacts(chats, args.prefix, args.zw_only)
    if not contacts and not args.from_whatsapp:
        print("The Karlon server has no unsaved-number chats right now. Read WhatsApp directly instead:\n"
              "  .\\karlon_status.ps1 -Pause   then   python export_unsaved_contacts.py --from-whatsapp")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    write_csv(contacts, out / "unsaved_contacts.csv", args.label)
    write_vcf(contacts, out / "unsaved_contacts.vcf", args.label)
    print(f"{len(contacts)} unsaved number(s) written to:")
    print(f"  {(out / 'unsaved_contacts.csv').resolve()}   (Google Contacts > Import)")
    print(f"  {(out / 'unsaved_contacts.vcf').resolve()}   (phone: Contacts > Import)")


if __name__ == "__main__":
    main()
