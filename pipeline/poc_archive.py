"""POCs taken from an Internet Archive copy. Owner decision (2026-12-15): a POC from an archive copy older than 6 months is "aging",
never verified, and queued to be rechecked against the live page. Shared by the build, the monthly update and the audit."""
import datetime, re

MAX_DAYS = 183   # about 6 months


def archive_date(poc_source):
    m = re.search(r'web\.archive\.org/web/(\d{8})', poc_source or '')
    if not m: return None
    try: return datetime.datetime.strptime(m.group(1), '%Y%m%d').date()
    except ValueError: return None


def has_poc(o):
    return any((o.get(k) or '').strip() for k in ('poc_name', 'poc_email', 'poc_phone'))


def aging_archive(o, today):
    """True when the org's POC comes from an archive copy older than 6 months."""
    d = archive_date(o.get('poc_source'))
    return bool(d and has_poc(o) and (today - d).days > MAX_DAYS)
