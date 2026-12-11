import React from "react";
import { SubscriptionListRow } from "../api-client";
import { formatDateNumeric } from "../utils/formatDateNumeric.ts";

interface SubscriptionStatusIconProps {
  row: SubscriptionListRow;
  trialPeriodEnabled: boolean;
}

const SubscriptionStatusIcon: React.FC<SubscriptionStatusIconProps> = ({
  row,
  trialPeriodEnabled,
}) => {
  function getIcon(): { icon: string; color: string; title: string } {
    if (row.cancelledAt) {
      return {
        icon: "free_cancellation",
        color: "var(--bs-danger)",
        title: `Gekündigt am ${formatDateNumeric(row.cancelledAt)}`,
      };
    }
    if (row.trialEndDate) {
      return {
        icon: "calendar_month",
        color: "var(--secondary)",
        title: `Probezeitraum läuft bis zum ${formatDateNumeric(row.trialEndDate)}`,
      };
    }
    if (trialPeriodEnabled && row.trialDisabled) {
      return {
        icon: "event_busy",
        color: "var(--bs-warning)",
        title: "Probezeit manuell deaktiviert",
      };
    }
    return {
      icon: "task_alt",
      color: "var(--primary)",
      title: `Vertrag läuft bis ${formatDateNumeric(row.endDate)}`,
    };
  }

  const { icon, color, title } = getIcon();
  return (
    <span className={"material-icons"} style={{ color }} title={title}>
      {icon}
    </span>
  );
};

export default SubscriptionStatusIcon;
