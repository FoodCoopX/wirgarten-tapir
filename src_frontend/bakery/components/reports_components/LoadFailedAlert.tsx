import React from "react";

interface LoadFailedAlertProps {
  // What could not be loaded, in the plural.
  name: string;
}

export const LoadFailedAlert: React.FC<LoadFailedAlertProps> = ({ name }) => (
  <div className="alert alert-danger py-2 px-2 mt-2 small" role="alert">
    Die {name} konnten nicht geladen werden. Bitte lade die Seite neu.
  </div>
);
