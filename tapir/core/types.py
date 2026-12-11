from dataclasses import dataclass


@dataclass(frozen=True)
class SelectOption:
    id: str
    label: str
