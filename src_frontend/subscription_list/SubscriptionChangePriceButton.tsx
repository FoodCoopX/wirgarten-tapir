import React, { useState } from "react";
import TapirButton from "../components/TapirButton.tsx";
import { ToastData } from "../types/ToastData.ts";
import SubscriptionChangePriceModal from "./SubscriptionChangePriceModal.tsx";

interface SubscriptionChangePriceButtonProps {
  subscriptionId: string | undefined;
  onChanged: () => void;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
}

const SubscriptionChangePriceButton: React.FC<
  SubscriptionChangePriceButtonProps
> = ({ subscriptionId, onChanged, setToastDatas }) => {
  const [showModal, setShowModal] = useState(false);

  return (
    <>
      <TapirButton
        icon={"euro"}
        variant={"outline-primary"}
        onClick={() => setShowModal(true)}
        disabled={!subscriptionId}
        tooltip={"Betrag ändern"}
        tootlipPosition={"bottom"}
      />
      {subscriptionId && (
        <SubscriptionChangePriceModal
          show={showModal}
          subscriptionId={subscriptionId}
          onHide={() => setShowModal(false)}
          onChanged={onChanged}
          setToastDatas={setToastDatas}
        />
      )}
    </>
  );
};

export default SubscriptionChangePriceButton;
