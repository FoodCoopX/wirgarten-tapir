import { createRoot } from "react-dom/client";
import AdminDashboardAssociationDataBase from "./AdminDashboardAssociationDataBase.tsx";
import DashboardOrderFeedback from "./DashboardOrderFeedback.tsx";
import DashboardPickupLocationCapacityBase from "./DashboardPickupLocationCapacityBase.tsx";
import DashboardPreferredBreadStats from "./DashboardPreferredBreadStats.tsx";

const domNodePickupLocations = document.getElementById(
  "dashboard_pickup_location_entry",
);
if (domNodePickupLocations) {
  const root = createRoot(domNodePickupLocations);

  root.render(<DashboardPickupLocationCapacityBase />);
} else {
  console.error("Failed to render pickup location capacities from React");
}

const bakeryStatsNode = document.getElementById("dashboard_bakery_stats_entry");
if (bakeryStatsNode) {
  const root = createRoot(bakeryStatsNode);
  root.render(<DashboardPreferredBreadStats />);
}

const domNodeAssociations = document.getElementById(
  "association_memberships_dashboard",
);
if (domNodeAssociations) {
  const root = createRoot(domNodeAssociations);
  root.render(<AdminDashboardAssociationDataBase />);
}

const domNodeOrderFeedback = document.getElementById(
  "dashboard_order_feedback_entry",
);
if (domNodeOrderFeedback) {
  const root = createRoot(domNodeOrderFeedback);
  root.render(
    <DashboardOrderFeedback
      biddingRoundEnabled={
        domNodeOrderFeedback.dataset.biddingRoundEnabled === "true"
      }
    />,
  );
}
