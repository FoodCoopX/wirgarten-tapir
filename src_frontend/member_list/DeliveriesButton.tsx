import React, { useState } from "react";
import TapirButton from "../components/TapirButton.tsx";
import DeliveryListModal from "./DeliveryListModal.tsx";

interface DeliveriesButtonProps {
  memberId: string | undefined;
}

const DeliveriesButton: React.FC<DeliveriesButtonProps> = ({ memberId }) => {
  const [showModal, setShowModal] = useState(false);

  return (
    <>
      <TapirButton
        icon={"local_shipping"}
        variant={"outline-secondary"}
        onClick={() => setShowModal(true)}
        disabled={!memberId}
        tooltip={"Lieferreihe anzeigen"}
        tootlipPosition={"bottom"}
      />
      {memberId && (
        <DeliveryListModal
          memberId={memberId}
          show={showModal}
          onHide={() => setShowModal(false)}
        />
      )}
    </>
  );
};

export default DeliveriesButton;
