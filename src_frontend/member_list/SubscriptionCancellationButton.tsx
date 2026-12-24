import React, { useState } from "react";
import TapirButton from "../components/TapirButton.tsx";
import SubscriptionCancellationModal from "../member_profile/subscription_cancellation/SubscriptionCancellationModal";
import { ToastData } from "../types/ToastData.ts";

interface SubscriptionCancellationButtonProps {
  memberId: string | undefined;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
}

const SubscriptionCancellationButton: React.FC<
  SubscriptionCancellationButtonProps
> = ({ memberId, setToastDatas }) => {
  const [showModal, setShowModal] = useState(false);

  return (
    <>
      <TapirButton
        icon={"contract_delete"}
        variant={"outline-danger"}
        onClick={() => setShowModal(true)}
        disabled={!memberId}
        tooltip={"Verträge kündigen"}
        tootlipPosition={"bottom"}
      />
      {memberId && (
        <SubscriptionCancellationModal
          show={showModal}
          memberId={memberId}
          onHide={() => setShowModal(false)}
          setToastDatas={setToastDatas}
          adminVersion={true}
        />
      )}
    </>
  );
};

export default SubscriptionCancellationButton;
