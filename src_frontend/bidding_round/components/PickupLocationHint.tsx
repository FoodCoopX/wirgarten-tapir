import React from "react";

import TapirHelpButton from "../../components/TapirHelpButton.tsx";

const FALLBACK_HINT =
  "Wenn du deinen Abholort oder deine Anteilsgröße zur neuen Saison ändern möchtest, mach das bitte vor der Gebotsabgabe. Den Abholort kannst du im Mitgliederbereich ändern; eine andere Anteilsgröße muss je nach Situation über die Organisation angepasst werden. In der Beitragsrunde selbst sind beide nicht einstellbar.";

const PickupLocationHint: React.FC<{ hint?: string }> = ({ hint }) => {
  return (
    <span className="ms-2">
      <TapirHelpButton buttonSize="sm" text={hint || FALLBACK_HINT} />
    </span>
  );
};

export default PickupLocationHint;
