def subscription_schema(data, status):
    return {
        "txnid": data.get("txnid"),
        "amount": data.get("amount"),
        "email": data.get("email"),
        "firstname": data.get("firstname"),
        "productinfo": data.get("productinfo"),
        "status": status,
        "raw": data
        **data
    }