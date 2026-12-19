# Kündigungsfrist für Mitgliedschaften

Mitglieder können ihre Genossenschaftsanteile oder ihre Vereinsmitgliedschaft
nicht selbst kündigen. Admins tragen die Kündigung in der Mitgliederliste ein.
Tapir schlägt dabei das Austrittsdatum vor und berechnet es aus der
Kündigungsfrist in der Konfiguration.

## Kündigungsfrist einstellen

In der "Konfiguration", Kategorie "Genossenschaft" bzw. "Verein":

- **Kündigungsfrist der Mitgliedschaft (Monate)**: die Frist laut Satzung, in
  ganzen Monaten.
- **Kündigung der Mitgliedschaft zum**: Monatsende, Quartalsende oder
  Jahresende.

Voreingestellt sind 12 Monate zum Jahresende. Passe die Werte an deine Satzung
an.

## So wird das Austrittsdatum berechnet

Tapir zählt die Frist ab dem Tag der Kündigung. Das Austrittsdatum ist das
nächste Monats-, Quartals- oder Jahresende ab dem Ende der Frist.

| Einstellung               | Kündigung am | Austritt zum |
|---------------------------|--------------|--------------|
| 12 Monate zum Jahresende  | 18.12.2026   | 31.12.2027   |
| 3 Monate zum Jahresende   | 30.09.2026   | 31.12.2026   |
| 3 Monate zum Jahresende   | 01.10.2026   | 31.12.2027   |
| 3 Monate zum Quartalsende | 15.01.2026   | 30.06.2026   |
| 1 Monat zum Monatsende    | 31.01.2026   | 28.02.2026   |

## Wo das Datum vorausgefüllt wird

Wähle in der Mitgliederliste das Mitglied aus und öffne:

- **Genossenschaft**: "Genossenschaftsanteile kündigen". Das Feld "Kündigung
  gültig zum" enthält das Austrittsdatum bei Kündigung am heutigen Tag. Wenn du
  das "Kündigungsdatum" änderst, wird dieses Feld nicht neu berechnet: Passe
  es dann von Hand an.
- **Verein**: "Vereinsmitgliedschaft kündigen". Das Feld "End-Datum" enthält
  das Austrittsdatum bei Kündigung am heutigen Tag. Hat die ausgewählte
  Mitgliedschaft schon ein End-Datum, bleibt dieses stehen.

Das vorgeschlagene Datum kannst du in beiden Dialogen ändern, zum Beispiel wenn
die Kündigung schon früher eingegangen ist.
