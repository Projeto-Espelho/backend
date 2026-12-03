"""Catalog publication is an operator task until an administrative identity exists."""
from fastapi import HTTPException


def require_catalog_operator() -> None:
    # No public role can publish definitions. Local seeds/operator commands remain available.
    raise HTTPException(status_code=403, detail="Catalog publication is restricted to local operator tools")
