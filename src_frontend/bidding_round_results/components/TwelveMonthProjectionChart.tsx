import React from "react";
import { Alert, Badge, Collapse, Form } from "react-bootstrap";
import { Bar } from "react-chartjs-2";

import TapirButton from "../../components/TapirButton.tsx";
import { interpolate } from "../../utils/interpolate.ts";
import { formatEuro } from "../../utils/resultsFormat.ts";
import type { TwelveMonthProjection } from "../types.ts";
import "../utils/chartSetup.ts";

interface TwelveMonthProjectionChartProps {
  show: boolean;
  onToggle: () => void;
  projection: TwelveMonthProjection | null;
  newMembersPerMonth: number;
  onNewMembersPerMonthChange: (membersPerMonth: number) => void;
}

const TwelveMonthProjectionChart: React.FC<TwelveMonthProjectionChartProps> = ({
  show,
  onToggle,
  projection,
  newMembersPerMonth,
  onNewMembersPerMonthChange,
}) => {
  return (
    <div className="mt-3">
      <TapirButton
        variant="link"
        size="sm"
        className="p-0"
        icon={show ? "expand_less" : "expand_more"}
        text={
          show ? "12-Monats-Prognose ausblenden" : "12-Monats-Prognose anzeigen"
        }
        onClick={onToggle}
      />
      <Collapse in={show} mountOnEnter unmountOnExit>
        <div className="mt-2 p-3 bg-light rounded">
          <h6 className="mb-1">{"12-Monats-Prognose"}</h6>
          <Alert variant="warning" className="small mb-2">
            <div className="fw-bold mb-1">
              {"Wofür ist die Prognose da?"}
            </div>
            <p className="mb-2">
              {
                "Sie hilft einzuschätzen, ob der Start der Vertragsperiode wirtschaftlich vertretbar ist, auch wenn noch nicht alle Anteile vergeben sind oder das zu deckende Jahresbudget noch nicht erreicht wird."
              }
            </p>
            <div className="fw-bold mb-1">{"Annahmen"}</div>
            <ul className="mb-1">
              <li>
                {
                  "Neue Mitglieder pro Monat laut Regler; jedes neue Mitglied zahlt das dynamische Durchschnittsgebot."
                }
              </li>
              <li>
                {
                  "Den tatsächlichen Solidarbeitrag der Mitglieder kennen wir nicht; die Prognose rechnet mit dem Durchschnittsgebot."
                }
              </li>
              <li>
                {
                  "Die Kosten entsprechen dem zu deckenden Jahresbudget geteilt durch 12 und werden gleichmäßig verteilt."
                }
              </li>
              <li>
                {
                  "Keine Kündigungen, keine Preisänderungen und keine Einmaleffekte."
                }
              </li>
            </ul>
            <div>
              {
                "Das ist eine Schätzung, keine Garantie. Die tatsächlichen Beiträge können abweichen."
              }
            </div>
          </Alert>
          <p className="text-muted small mb-2">
            {
              "Der Graph zeigt den kumulierten Saldo (Beiträge − anteilige Kosten) über 12 Monate: unter der 0-Linie = Verlust, Erreichen der 0-Linie = Break-even."
            }
          </p>
          <Form.Group className="mb-2">
            <Form.Label className="small mb-0">
              {"Neue Mitglieder je Monat:"}{" "}
              <strong>{newMembersPerMonth}</strong>
            </Form.Label>
            <Form.Range
              min={1}
              max={Math.max(1, Math.ceil(projection?.openShares ?? 1))}
              step={1}
              value={newMembersPerMonth}
              onChange={(event) =>
                onNewMembersPerMonthChange(Number(event.target.value))
              }
              aria-label={"Neue Mitglieder je Monat"}
            />
          </Form.Group>
          <div className="mb-2">
            {projection?.breakEvenMonth != null ? (
              <Badge bg="success">
                {interpolate(
                  "Break-even ab Monat {month} — positiver Saldo nach 12 Monaten: +{amount}",
                  {
                    month: projection.breakEvenMonth,
                    amount: formatEuro(projection.saldoAfterTwelveMonths),
                  },
                )}
              </Badge>
            ) : (
              <Badge bg="danger">
                {interpolate(
                  "Kein Break-even in 12 Monaten — Saldo: {amount}",
                  {
                    amount: formatEuro(projection?.saldoAfterTwelveMonths ?? 0),
                  },
                )}
              </Badge>
            )}
          </div>
          <Bar
            data={projection?.chartData ?? { labels: [], datasets: [] }}
            options={{
              responsive: true,
              scales: {
                members: {
                  position: "left",
                  suggestedMin: 0,
                  title: {
                    display: true,
                    text: "Neue Mitglieder (kumuliert)",
                  },
                },
                saldo: {
                  position: "right",
                  grid: { drawOnChartArea: false },
                  title: {
                    display: true,
                    text: "Saldo (€)",
                  },
                },
              },
            }}
          />
        </div>
      </Collapse>
    </div>
  );
};

export default TwelveMonthProjectionChart;
