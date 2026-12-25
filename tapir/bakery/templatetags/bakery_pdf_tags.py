from django import template

register = template.Library()


@register.filter
def get_item(dictionary, key):
    """{{ mydict|get_item:key }} → mydict[key]"""
    if isinstance(dictionary, dict):
        return dictionary.get(key, "")
    return None


@register.filter
def in_blocks_of(items, size):
    """The items in lists of at most size, so that a table each fits the page."""
    return [items[i : i + size] for i in range(0, len(items), size)] or [[]]
