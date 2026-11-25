# Architecture Decision Records

An ADR records a decision that shapes Tapir beyond a single change: what was decided, why, and what
follows from it. The records use the Markdown format of the original ADR practice.

## Numbering

The number is four digits and assigned in order: `0001`, `0002`, ... A number is never reused and a
file is never renumbered. A superseded decision keeps its number and gains a "superseded by ADR
XXXX" note at the top instead of being deleted. New decisions take the next free number.

A reserved number has no file yet: the decision belongs to a feature that is not implemented, and
the number is kept free so the decision gets the place it was planned for.

## Index

| Number | Title                                                                                                       | Status                |
| ------ | ----------------------------------------------------------------------------------------------------------- | --------------------- |
| 0001   | Bidding round (Losverfahren)                                                                                | reserved, no file yet |
| 0002   | [Rechnungsstellung in Tapir (inkl. Umsatzsteuer)](0002-invoice.md)                                           | accepted, implemented |
