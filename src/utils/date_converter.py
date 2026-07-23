from datetime import UTC, datetime

def iso_to_unix_timestamp_ns(date: str) -> int:
    if date.endswith("Z"):
        date = date[:-1] + "+00:00"

    frac_ns = 0
    if "." in date: 
        head, rest = date.split(".", 1)
        digits = ""
        for i, ch in enumerate(rest):
            if ch.isdigit():
                digits += ch
            else: 
                head += rest[i:]
                break

        frac_ns = int(digits.ljust(9, "0")[:9])
        date = head

    dt_obj = datetime.fromisoformat(date)
    if dt_obj.tzinfo is None:
        dt_obj = dt_obj.replace(tzinfo=UTC)
    return int(dt_obj.timestamp()) * 1_000_000 + frac_ns
    
    