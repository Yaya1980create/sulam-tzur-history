#!/usr/bin/env python3
"""Refresh only the Hebrew-calendar history feed from Chabad.org."""
import json
import re
from datetime import datetime, timedelta
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo
from bs4 import BeautifulSoup

TZ = ZoneInfo("Asia/Jerusalem")
UA = "SulamTzurHistory/1.0 (public educational site; source links included)"

def get(url):
    req = Request(url, headers={"User-Agent": UA, "Accept": "application/json,text/html;q=0.9,*/*;q=0.8"})
    with urlopen(req, timeout=25) as response:
        return response.read().decode("utf-8", errors="replace")

def get_json(url):
    return json.loads(get(url))

now = datetime.now(TZ)
today_iso = now.date().isoformat()
# The scheduled run is at 21:15 Asia/Jerusalem, after Jerusalem sunset.
params = urlencode({"cfg":"json", "date":today_iso, "g2h":"1", "strict":"1", "gs":"on"})
hebrew = get_json("https://www.hebcal.com/converter?" + params)
next_day = now.date() + timedelta(days=1)
tdate = f"{next_day.month}/{next_day.day}/{next_day.year}"
source = f"https://www.chabad.org/calendar/view/day.asp?tdate={tdate}&show=8#history"
plain = BeautifulSoup(get(source), "html.parser").get_text(" ", strip=True)
start = plain.find("Jewish History")
if start < 0:
    raise RuntimeError("Chabad calendar page did not contain its Jewish History section")
start += len("Jewish History")
end = plain.find("Laws and Customs", start)
section = (plain[start:end] if end >= 0 else plain[start:start + 2400]).strip()
section = re.sub(r"\s+", " ", section).strip()
events = []
if section:
    title_match = re.match(r"(.{4,180}?)(?=\s+On the\s+\d|\s+In the\s+\d|\s+The\s+\d|\s+Link:|$)", section, re.I)
    title = (title_match.group(1) if title_match else section[:150]).strip(" .;—-")
    # Reject entries that are primarily about a person's birth or death.
    if not re.search(r"\b(birth|birthday|born|death|died|yahrzeit|passed away|memorial)\b", title, re.I):
        # If the source gives an explicit Hebrew-calendar date, require an exact match.
        explicit = re.search(r"\b(?:on|of) the\s+(\d{1,2})(?:st|nd|rd|th)?\s+of\s+(Nisan|Iyyar|Iyar|Sivan|Tamuz|Tammuz|Av|Elul|Tishrei|Cheshvan|Heshvan|Kislev|Tevet|Teves|Shvat|Shevat|Adar(?:\s+(?:I|II|1|2))?)\b", section, re.I)
        if explicit:
            source_day = int(explicit.group(1))
            source_month = explicit.group(2).lower().replace("teves", "tevet").replace("iy ar", "iyyar")
            target_month = str(hebrew.get("hm", "")).lower()
            month_aliases = {"iy ar":"iyyar", "iyar":"iyyar", "heshvan":"cheshvan", "tammuz":"tamuz", "teves":"tevet", "shevat":"shvat"}
            source_month = month_aliases.get(source_month, source_month)
            target_month = month_aliases.get(target_month, target_month)
            if source_day == int(hebrew.get("hd", 0)) and source_month == target_month:
                events.append({"title": title, "summary": section[:800], "source": source})
        else:
            events.append({"title": title, "summary": section[:800], "source": source})

record = {
    "gregorianDate": today_iso,
    "hy": int(hebrew["hy"]),
    "hm": hebrew["hm"],
    "hd": int(hebrew["hd"]),
    "hebrew": re.sub(r"[\u0591-\u05C7]", "", hebrew.get("hebrew", "")),
    "updatedAt": now.strftime("%Y-%m-%d %H:%M Asia/Jerusalem"),
    "source": source,
    "events": events,
}
with open("history-he.json", "w", encoding="utf-8") as f:
    json.dump(record, f, ensure_ascii=False, indent=2)
    f.write("\n")
print(f"Updated Hebrew history feed for {record['hebrew']}: {len(events)} matching event(s)")