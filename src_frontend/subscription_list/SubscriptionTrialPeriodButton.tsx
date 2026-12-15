import React, { useState } from "react";
import TapirButton from "../components/TapirButton.tsx";
import { ToastData } from "../types/ToastData.ts";
import SubscriptionTrialPeriodModal from "./SubscriptionTrialPeriodModal.tsx";

interface SubscriptionTrialPeriodButtonProps {
  subscriptionId: string | undefined;
  onChanged: () => void;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
}

const SubscriptionTrialPeriodButton: React.FC<
  SubscriptionTrialPeriodButtonProps
> = ({ subscriptionId, onChanged, setToastDatas }) => {
  const [showModal, setShowModal] = useState(false);

  return (
    <>
      <TapirButton
        icon={"hourglass_empty"}
        variant={"outline-primary"}
        onClick={() => setShowModal(true)}
        disabled={!subscriptionId}
        tooltip={"Probezeit aktivieren/deaktivieren"}
        tootlipPosition={"bottom"}
      />
      {subscriptionId && (
        <SubscriptionTrialPeriodModal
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

export default SubscriptionTrialPeriodButton;
