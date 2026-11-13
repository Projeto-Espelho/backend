"""Shared conflict checks for transactional domain seeds."""


def ensure_values(record: object, expected: dict) -> None:
    for field, value in expected.items():
        if getattr(record, field) != value:
            raise ValueError(f"Seed conflict: {type(record).__name__}.{field}; existing data was not changed")
