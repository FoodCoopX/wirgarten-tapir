import React from "react";
import { Alert, Card, Table } from "react-bootstrap";

import { Round } from "../../api-client/models/Round.ts";
import RoundActions from "./RoundActions.tsx";

interface RoundsTableProps {
  rounds: Round[];
  onStart: (round: Round) => void;
  onClose: (round: Round) => void;
  onReopen: (round: Round) => void;
  onEdit: (round: Round) => void;
  onDelete: (round: Round) => void;
}

const RoundsTable: React.FC<RoundsTableProps> = ({
  rounds,
  onStart,
  onClose,
  onReopen,
  onEdit,
  onDelete,
}) => {
  return (
    <Card>
      <Card.Header>
        <strong>Vorhandene Runden</strong>
      </Card.Header>
      <Card.Body className={"p-0"}>
        {rounds.length === 0 ? (
          <Alert variant={"info"} className={"m-3"}>
            Noch keine Beitragsrunde angelegt.
          </Alert>
        ) : (
          <Table responsive hover className={"mb-0"}>
            <thead>
              <tr>
                <th>Name</th>
                <th>Status</th>
                <th>Ende</th>
                <th>Ziel (€/Jahr)</th>
                <th>Gebote</th>
                <th>Aktionen</th>
              </tr>
            </thead>
            <tbody>
              {rounds.map((round) => (
                <tr key={round.id}>
                  <td>{round.name}</td>
                  <td>{round.status}</td>
                  <td>{new Date(round.endAt).toLocaleString("de-DE")}</td>
                  <td>{round.product?.targetAmountPerYear ?? "–"}</td>
                  <td>{round.hasBids ? "ja" : "nein"}</td>
                  <td>
                    <RoundActions
                      round={round}
                      onStart={onStart}
                      onClose={onClose}
                      onReopen={onReopen}
                      onEdit={onEdit}
                      onDelete={onDelete}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
      </Card.Body>
    </Card>
  );
};

export default RoundsTable;
