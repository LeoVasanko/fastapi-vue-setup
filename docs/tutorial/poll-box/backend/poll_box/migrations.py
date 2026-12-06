"""Database schema migrations."""


# Kanta §9: transform persisted raw data before decoding the current schema.
def migrate_v1(data: dict) -> None:
    """Anonymise old voting records' IP addresses."""
    for poll in data["polls"].values():
        poll["votes"] = {
            f"{index:04x}": option for index, option in enumerate(poll["votes"].values())
        }
