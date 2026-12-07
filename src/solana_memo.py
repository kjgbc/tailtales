"""Unsigned Solana memo-transaction templates for TailTales (stdlib only).

Each story can be carried on-chain as a Memo-program instruction carrying
a short story digest (headline + key figures). The template moves 0 SOL:
it contains exactly one instruction (the Memo program) and no transfer.

This module NEVER signs, NEVER holds a keypair, and NEVER sends anything.
The JSON it produces is an unsigned template: the user pastes it into
their own wallet, which fetches a fresh blockhash and signs it there.
"""

import json

MEMO_PROGRAM_ID = "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr"
MAX_MEMO_BYTES = 566  # memo payload limit for a single Memo instruction
BASE58_ALPHABET = set("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz")

TEMPLATE_WARNING = ("UNSIGNED TEMPLATE -- sign in your own wallet before "
                    "sending. No SOL moves in this transaction.")


def is_base58(value):
    return (isinstance(value, str) and len(value) > 0
            and all(ch in BASE58_ALPHABET for ch in value))


def _truncate_utf8(text, max_bytes):
    """Truncate to <= max_bytes UTF-8 bytes without splitting a character."""
    encoded = text.encode("utf-8")
    if len(encoded) <= max_bytes:
        return text
    cut = encoded[:max_bytes]
    while cut:
        try:
            return cut.decode("utf-8")
        except UnicodeDecodeError:
            cut = cut[:-1]
    return ""


def build_memo_text(story, max_bytes=MAX_MEMO_BYTES):
    """One-line story digest for the Memo instruction, <= max_bytes UTF-8."""
    headline = (story or {}).get("headline", "")
    bullets = (story or {}).get("bullets") or []
    date = (story or {}).get("generated_date", "")
    key_figure = bullets[0] if bullets else ""
    text = f"TailTales {date} | {headline}"
    if key_figure:
        text += f" | {key_figure}"
    return _truncate_utf8(text, max_bytes)


def build_memo_template(story, fee_payer=""):
    """Unsigned memo-transaction template (JSON-serialisable dict)."""
    memo_text = build_memo_text(story)
    return {
        "label": "TailTales story memo -- UNSIGNED TEMPLATE",
        "warning": TEMPLATE_WARNING,
        "network": "solana-mainnet",
        "story_id": (story or {}).get("id", ""),
        "story_type": (story or {}).get("type", ""),
        "fee_payer": fee_payer or "YOUR_WALLET_ADDRESS",
        "recent_blockhash": "FETCH_AT_SIGNING_TIME",
        "lamports": 0,
        "sol_transferred": 0,
        "memo_bytes": len(memo_text.encode("utf-8")),
        "memo_max_bytes": MAX_MEMO_BYTES,
        "instructions": [
            {
                "program": "Memo",
                "program_id": MEMO_PROGRAM_ID,
                "data": memo_text,
                "accounts": [],
            }
        ],
    }


def validate_template(template):
    """Return a list of problems; [] means the template is well-formed.

    Checks: exactly one Memo instruction, valid base58 program id,
    memo within the byte limit, 0 lamports / 0 SOL, no transfer instruction,
    unsigned placeholders present.
    """
    errors = []
    if not isinstance(template, dict):
        return ["template is not an object"]
    if template.get("lamports") != 0 or template.get("sol_transferred") != 0:
        errors.append("template must transfer 0 lamports / 0 SOL")
    if "UNSIGNED" not in str(template.get("label", "")):
        errors.append("template must be labelled UNSIGNED")
    if template.get("recent_blockhash") != "FETCH_AT_SIGNING_TIME":
        errors.append("recent_blockhash must be the FETCH_AT_SIGNING_TIME placeholder")
    instructions = template.get("instructions")
    if not isinstance(instructions, list) or len(instructions) != 1:
        errors.append("template must contain exactly one instruction")
        return errors
    ix = instructions[0]
    if ix.get("program_id") != MEMO_PROGRAM_ID:
        errors.append("instruction program_id must be the Memo program")
    if not is_base58(ix.get("program_id", "")):
        errors.append("program_id is not valid base58")
    data = ix.get("data", "")
    if not isinstance(data, str) or not data:
        errors.append("memo data must be a non-empty string")
    elif len(data.encode("utf-8")) > MAX_MEMO_BYTES:
        errors.append(f"memo data exceeds {MAX_MEMO_BYTES} bytes")
    if ix.get("program") != "Memo":
        errors.append("instruction program must be Memo")
    return errors


def template_json(template):
    return json.dumps(template, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
