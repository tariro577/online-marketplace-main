from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.inclusion_tag("components/_field.html")
def field(bound_field, force_invalid=False, described_by=""):
    widget = bound_field.field.widget
    attrs = {}
    described_by_ids = []
    if bound_field.help_text:
        described_by_ids.append(f"{bound_field.id_for_label}_help")
    if bound_field.errors or force_invalid:
        attrs["aria-invalid"] = "true"
    if bound_field.errors:
        described_by_ids.append(f"{bound_field.id_for_label}_error")
    if described_by and force_invalid:
        described_by_ids.append(described_by)
    if described_by_ids:
        attrs["aria-describedby"] = " ".join(described_by_ids)
    return {"field": bound_field, "widget": bound_field.as_widget(attrs=attrs)}


@register.filter
def money(value):
    if value in (None, ""):
        return "—"
    try:
        amount = Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        return value
    return f"${amount:,.2f}"


@register.filter
def initials(value):
    parts = [part for part in str(value).replace("_", " ").replace("-", " ").split() if part]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][0].upper()
    return (parts[0][0] + parts[-1][0]).upper()
