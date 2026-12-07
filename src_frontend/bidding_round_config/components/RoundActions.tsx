import React from "react";

import { Round } from "../../api-client/models/Round.ts";
import TapirButton from "../../components/TapirButton.tsx";

interface RoundActionsProps {
  round: Round;
  onStart: (round: Round) => void;
  onClose: (round: Round) => void;
  onReopen: (round: Round) => void;
  onEdit: (round: Round) => void;
  onDelete: (round: Round) => void;
}

const RoundActions: React.FC<RoundActionsProps> = ({
  round,
  onStart,
  onClose,
  onReopen,
  onEdit,
  onDelete,
}) => {
  function openResults() {
    window.location.href = `/bidding_rounds/admin/${round.id}/results`;
  }

  return (
    <div className={"d-flex flex-wrap gap-1"}>
      {round.status === "configuration" && (
        <TapirButton
          size={"sm"}
          variant={"primary"}
          icon={"play_arrow"}
          text={"Starten"}
          onClick={() => onStart(round)}
        />
      )}
      {round.status === "active" && (
        <TapirButton
          size={"sm"}
          variant={"primary"}
          icon={"stop_circle"}
          text={"Schließen"}
          onClick={() => onClose(round)}
        />
      )}
      {round.status === "closed" && !round.contractsCreatedAt && (
        <TapirButton
          size={"sm"}
          variant={"primary"}
          icon={"replay"}
          text={"Öffnen"}
          onClick={() => onReopen(round)}
        />
      )}
      <TapirButton
        size={"sm"}
        variant={"outline-primary"}
        icon={"edit"}
        text={"Bearbeiten"}
        onClick={() => onEdit(round)}
      />
      <TapirButton
        size={"sm"}
        variant={"outline-secondary"}
        icon={"bar_chart"}
        text={"Auswertung"}
        onClick={openResults}
      />
      <TapirButton
        size={"sm"}
        variant={"outline-danger"}
        icon={"delete"}
        text={"Löschen"}
        onClick={() => onDelete(round)}
      />
    </div>
  );
};

export default RoundActions;
