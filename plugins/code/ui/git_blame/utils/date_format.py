# Python imports
from datetime import date, datetime, timedelta

# Lib imports

# Application imports



def to_date(time: datetime, today: date = None) -> str:
    """ As IntelliJ does in its gutter, such as 'Today' or '3/21/26'. """
    today = today or date.today()

    if time.date() == today:                       return "Today"
    if time.date() == today - timedelta(days = 1): return "Yesterday"

    return f"{time.month}/{time.day}/{time:%y}"

def to_date_time(time: datetime) -> str:
    """ Such as '3/21/26, 2:16 PM'. """
    half = "AM" if time.hour < 12 else "PM"
    return f"{time.month}/{time.day}/{time:%y}, {time.hour % 12 or 12}:{time:%M} {half}"
