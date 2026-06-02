from frappe import _


def get_data(data):
	data.setdefault("internal_links", {})

	data["internal_links"]["BOM"] = ["custom_connected_boms", "bom"]
	data["transactions"].append({"label": _("BOM"), "items": ["BOM"]})

	return data
