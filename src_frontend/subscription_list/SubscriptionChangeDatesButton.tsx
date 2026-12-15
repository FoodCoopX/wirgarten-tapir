import React, { useState } from "react";
import TapirButton from "../components/TapirButton.tsx";
import { ToastData } from "../types/ToastData.ts";
import SubscriptionChangeDatesModal from "./SubscriptionChangeDatesModal.tsx";

interface SubscriptionChangeDatesButtonProps {
  subscriptionId: string | undefined;
  onChanged: () => void;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
}

const SubscriptionChangeDatesButton: React.FC<
  SubscriptionChangeDatesButtonProps
> = ({ subscriptionId, onChanged, setToastDatas }) => {
  const [showModal, setShowModal] = useState(false);

  return (
    <>
      <TapirButton
        icon={"edit_calendar"}
        variant={"outline-primary"}
        onClick={() => setShowModal(true)}
        disabled={!subscriptionId}
        tooltip={"Vertragsstart-anpassen/Sonderkündigung"}
        tootlipPosition={"bottom"}
      />
      {subscriptionId && (
        <SubscriptionChangeDatesModal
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

export default SubscriptionChangeDatesButton;
