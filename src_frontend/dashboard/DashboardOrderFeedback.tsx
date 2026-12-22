import React from "react";
import { Col, Row } from "react-bootstrap";
import OrderFeedbackList from "./OrderFeedbackList.tsx";

interface DashboardOrderFeedbackProps {
  biddingRoundEnabled: boolean;
}

const DashboardOrderFeedback: React.FC<DashboardOrderFeedbackProps> = ({
  biddingRoundEnabled,
}) => {
  if (!biddingRoundEnabled) {
    return <OrderFeedbackList source={"all"} />;
  }

  return (
    <Row className={"g-4"}>
      <Col lg={6}>
        <h4 className={"text-center"}>Bestellwizard</h4>
        <OrderFeedbackList source={"bestell_wizard"} />
      </Col>
      <Col lg={6}>
        <h4 className={"text-center"}>Bieterrunde</h4>
        <OrderFeedbackList source={"bidding_round"} />
      </Col>
    </Row>
  );
};

export default DashboardOrderFeedback;
