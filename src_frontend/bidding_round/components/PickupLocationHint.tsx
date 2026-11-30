import React from "react";

import TapirButton from "../../components/TapirButton.tsx";

const PickupLocationHint: React.FC<{ hint?: string }> = ({ hint }) => {
  return (
    <TapirButton
      variant="outline-secondary"
      size="sm"
      icon="info"
      className="ms-2 py-0 px-1"
      tooltip={hint || "Du kannst deinen Abholort im Mitgliederbereich ändern."}
    />
  );
};

export default PickupLocationHint;
