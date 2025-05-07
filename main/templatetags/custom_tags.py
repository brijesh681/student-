# templatetags/custom_tags.py
from django import template
from django.urls import resolve
import json
register = template.Library()


@register.simple_tag
def active(request, url_name):
    """
    Returns 'active' if the current URL matches the given URL name.
    """
    current_url = resolve(request.path_info).url_name
    return "active" if current_url == url_name else ""


@register.filter
def to_json(value):
    return json.dumps(value)