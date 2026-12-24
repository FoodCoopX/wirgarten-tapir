import React from "react";
import { SelectOption } from "../api-client";
import TapirHelpButton from "./TapirHelpButton.tsx";

interface MembershipTypeFilterHelpButtonProps {
  options: SelectOption[];
}

const MembershipTypeFilterHelpButton: React.FC<
  MembershipTypeFilterHelpButtonProps
> = ({ options }) => {
  if (!options.some((option) => option.id === "student")) {
    return null;
  }

  return (
    <TapirHelpButton
      title={"Ohne Genossenschaftsanteile"}
      buttonSize={"sm"}
      text={
        <>
          <p>
            <strong>Befreit:</strong> Die Person hat heute keine
            Genossenschaftsanteile und das Häkchen für die Befreiung ist
            gesetzt.
          </p>
          <p>
            <strong>Nicht befreit:</strong> Die Person hat heute keine
            Genossenschaftsanteile und das Häkchen ist nicht gesetzt, z. B. weil
            ihre gezeichneten Anteile erst später gelten.
          </p>
          <p className={"mb-0"}>
            Das Häkchen setzt die Person selbst im Bestellformular. Du kannst es
            im Mitgliederbereich bei den persönlichen Daten ändern.
          </p>
        </>
      }
    />
  );
};

export default MembershipTypeFilterHelpButton;
