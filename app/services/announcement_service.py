"""Business logic for SaaS Platform Announcements: sanitization, scheduling, targeting, and read tracking."""
from datetime import datetime
from html import escape, unescape
from html.parser import HTMLParser
import re

from app.models.saas_model import (
    get_announcement,
    get_announcement_read_rows,
    list_announcements,
    list_companies,
    list_platform_users,
)

ANNOUNCEMENT_CATEGORIES = (
    "Maintenance",
    "System Updates",
    "New Features",
    "Security Alerts",
    "General Notices",
)

ANNOUNCEMENT_PRIORITIES = ("Low", "Medium", "High", "Critical")

_ALLOWED_TAGS = {"p", "br", "strong", "b", "em", "i", "u", "ul", "ol", "li", "a"}


class _SafeHTMLSanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.out = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in ("script", "style", "iframe", "object"):
            self._skip_depth += 1
            return
        if self._skip_depth or tag not in _ALLOWED_TAGS:
            return
        if tag == "a":
            href = ""
            for k, v in attrs:
                if k.lower() == "href" and v:
                    val = v.strip()
                    if val.startswith(("http://", "https://", "/")):
                        href = escape(val, quote=True)
            if href:
                self.out.append(f'<a href="{href}" target="_blank" rel="noopener noreferrer">')
            else:
                self.out.append("<a>")
        elif tag == "br":
            self.out.append("<br>")
        else:
            self.out.append(f"<{tag}>")

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in ("script", "style", "iframe", "object"):
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if not self._skip_depth and tag in _ALLOWED_TAGS and tag != "br":
            self.out.append(f"</{tag}>")

    def handle_data(self, data):
        if not self._skip_depth:
            self.out.append(escape(data))

    def handle_entityref(self, name):
        if not self._skip_depth:
            self.out.append(f"&{name};")

    def handle_charref(self, name):
        if not self._skip_depth:
            self.out.append(f"&#{name};")


def sanitize_announcement_html(raw_html):
    parser = _SafeHTMLSanitizer()
    parser.feed(raw_html or "")
    parser.close()
    return "".join(parser.out).strip()


def strip_html_tags(text):
    plain = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", unescape(plain)).strip()


def parse_csv_tokens(raw):
    if isinstance(raw, (list, tuple)):
        return [str(x).strip() for x in raw if str(x).strip()]
    return [p.strip() for p in str(raw or "").split(",") if p.strip()]


def parse_id_set(raw):
    out = set()
    for tok in parse_csv_tokens(raw):
        if tok.isdigit():
            out.add(int(tok))
    return out


def _as_datetime(val):
    if not val:
        return None
    if isinstance(val, datetime):
        return val
    s = str(val).strip().replace("Z", "")
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def compute_announcement_status(ann, now=None):
    now = now or datetime.now()
    if not ann.get("is_published"):
        return "draft"
    exp = _as_datetime(ann.get("expires_at"))
    if exp and now > exp:
        return "expired"
    pub = _as_datetime(ann.get("publish_at"))
    if pub and now < pub:
        return "scheduled"
    return "published"


def announcement_matches_user(ann, user_id, company_id, role, custom_role_key=None):
    norm_role = "company_admin" if (role or "").lower() == "admin" else (role or "").lower()
    atype = (ann.get("audience_type") or "all").lower()
    legacy_aud = (ann.get("audience") or "all").lower()

    if atype == "all":
        if legacy_aud == "admins":
            return norm_role in ("company_admin", "super_admin")
        if legacy_aud == "technicians":
            return norm_role == "technician"
        if legacy_aud == "employees":
            return norm_role == "user"
        return True

    if atype == "organizations":
        org_ids = parse_id_set(ann.get("target_org_ids"))
        if not company_id or int(company_id) not in org_ids:
            return False
        role_filters = {r.lower() for r in parse_csv_tokens(ann.get("target_roles"))}
        if role_filters:
            return norm_role in role_filters or (custom_role_key and custom_role_key.lower() in role_filters)
        return True

    if atype == "roles":
        role_filters = {r.lower() for r in parse_csv_tokens(ann.get("target_roles"))}
        return norm_role in role_filters or (bool(custom_role_key) and custom_role_key.lower() in role_filters)

    if atype == "users":
        uids = parse_id_set(ann.get("target_user_ids"))
        return bool(user_id) and int(user_id) in uids

    return False


def _eligible_recipients_for_ann(ann, active_users):
    recipients = []
    for u in active_users:
        if (u.get("role") or "").lower() == "super_admin":
            continue
        if announcement_matches_user(
            ann,
            u.get("id"),
            u.get("company_id"),
            u.get("role"),
            u.get("custom_role_key"),
        ):
            recipients.append(u)
    return recipients


def _target_summary(ann, org_map):
    atype = (ann.get("audience_type") or "all").lower()
    if atype == "all":
        legacy = (ann.get("audience") or "all").lower()
        return {
            "all": "All Organizations & Roles",
            "admins": "All Company Admins",
            "technicians": "All Technicians",
            "employees": "All Employees",
        }.get(legacy, "All Organizations")
    if atype == "organizations":
        oids = sorted(parse_id_set(ann.get("target_org_ids")))
        names = [org_map.get(oid, f"Org #{oid}") for oid in oids[:3]]
        suffix = f" +{len(oids) - 3} more" if len(oids) > 3 else ""
        return f"Orgs: {', '.join(names)}{suffix}" if names else "Selected Organizations (0)"
    if atype == "roles":
        roles = parse_csv_tokens(ann.get("target_roles"))
        return f"Roles: {', '.join(r.replace('_', ' ').title() for r in roles)}" if roles else "Selected Roles"
    if atype == "users":
        uids = parse_id_set(ann.get("target_user_ids"))
        return f"Specific Users ({len(uids)})"
    return "All Organizations"


def enrich_announcement(ann, active_users=None, org_map=None, read_user_ids=None, now=None):
    row = dict(ann)
    now = now or datetime.now()
    status = compute_announcement_status(row, now)
    row["status"] = status
    row["is_active"] = status == "published"
    row["category"] = row.get("category") or "General Notices"
    row["priority"] = row.get("priority") or "Medium"
    row["plain_message"] = strip_html_tags(row.get("message") or "")
    row["target_org_ids_list"] = sorted(parse_id_set(row.get("target_org_ids")))
    row["target_roles_list"] = parse_csv_tokens(row.get("target_roles"))
    row["target_user_ids_list"] = sorted(parse_id_set(row.get("target_user_ids")))
    if org_map is not None:
        row["target_summary"] = _target_summary(row, org_map)
    if active_users is not None:
        recipients = _eligible_recipients_for_ann(row, active_users)
        recipient_ids = {u["id"] for u in recipients}
        reads = (read_user_ids or set()) & recipient_ids if row.get("is_published") else set()
        delivered = len(recipients) if status in ("published", "expired") else 0
        row["delivered_count"] = delivered
        row["read_count"] = len(reads) if status in ("published", "expired") else 0
        row["unread_count"] = max(0, delivered - row["read_count"])
        row["read_rate_pct"] = round((row["read_count"] / delivered) * 100) if delivered else 0
    return row


def list_announcements_with_metrics():
    raw_anns = list_announcements()
    companies = list_companies()
    org_map = {c["id"]: c["name"] for c in companies}
    all_users = list_platform_users()
    active_users = [
        u for u in all_users
        if (u.get("status") or "active").lower() in ("active", "enabled")
    ]
    reads_by_ann = {}
    for r in get_announcement_read_rows():
        reads_by_ann.setdefault(r["announcement_id"], set()).add(r["user_id"])

    now = datetime.now()
    enriched = [
        enrich_announcement(a, active_users=active_users, org_map=org_map, read_user_ids=reads_by_ann.get(a["id"], set()), now=now)
        for a in raw_anns
    ]
    summary = {
        "total": len(enriched),
        "published": sum(1 for a in enriched if a["status"] == "published"),
        "scheduled": sum(1 for a in enriched if a["status"] == "scheduled"),
        "draft": sum(1 for a in enriched if a["status"] == "draft"),
        "expired": sum(1 for a in enriched if a["status"] == "expired"),
        "total_reads": sum(a.get("read_count", 0) for a in enriched),
    }
    return enriched, summary


def get_announcement_tracking(ann_id):
    ann = get_announcement(ann_id)
    if not ann:
        return None
    companies = list_companies()
    org_map = {c["id"]: c["name"] for c in companies}
    active_users = [
        u for u in list_platform_users()
        if (u.get("status") or "active").lower() in ("active", "enabled")
    ]
    read_rows = get_announcement_read_rows(ann_id)
    read_map = {r["user_id"]: r for r in read_rows}
    recipients = _eligible_recipients_for_ann(ann, active_users)
    enriched = enrich_announcement(ann, active_users=active_users, org_map=org_map, read_user_ids=set(read_map.keys()))

    unread_users = [
        {
            "id": u["id"],
            "name": u["name"],
            "email": u["email"],
            "role": u["role"],
            "company_name": u.get("company_name") or org_map.get(u.get("company_id"), "Workspace"),
        }
        for u in recipients
        if u["id"] not in read_map
    ]
    return {
        "announcement": enriched,
        "readers": read_rows,
        "unread_users": unread_users[:100],
        "delivered_count": enriched["delivered_count"],
        "read_count": enriched["read_count"],
        "unread_count": enriched["unread_count"],
    }


def list_active_announcements_for_user(user_id, company_id, role, custom_role_key=None):
    raw_anns = list_announcements(published_only=True)
    reads = {
        r["announcement_id"]
        for r in get_announcement_read_rows()
        if r.get("user_id") == user_id
    }
    now = datetime.now()
    active = []
    for a in raw_anns:
        if compute_announcement_status(a, now) != "published":
            continue
        if not announcement_matches_user(a, user_id, company_id, role, custom_role_key):
            continue
        item = enrich_announcement(a, now=now)
        item["is_read"] = a["id"] in reads
        active.append(item)

    prio_rank = {"Critical": 4, "High": 3, "Medium": 2, "Low": 1}
    active.sort(key=lambda x: (x["is_read"], -prio_rank.get(x.get("priority"), 2), -x["id"]))
    return active
