from datetime import datetime

def isoToUnix(date: str) -> int:
    dt_obj = datetime.fromisoformat(date)
    unix_timestamp = dt_obj.timestamp()

    return int(unix_timestamp)
    
    