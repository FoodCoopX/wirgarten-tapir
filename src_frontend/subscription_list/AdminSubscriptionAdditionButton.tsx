import React, { useState } from "react";
import TapirButton from "../components/TapirButton.tsx";
import { ToastData } from "../types/ToastData.ts";
import AdminSubscriptionAdditionModal from "./AdminSubscriptionAdditionModal.tsx";

interface AdminSubscriptionAdditionButtonProps {
  memberId: string | undefined;
  onChanged: () => void;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
}

const AdminSubscriptionAdditionButton: React.FC<
  AdminSubscriptionAdditionButtonProps
> = ({ memberId, onChanged, setToastDatas }) => {
  const [showModal, setShowModal] = useState(false);

  return (
    <>
      <TapirButton
        icon={"post_add"}
        variant={"outline-success"}
        onClick={() => setShowModal(true)}
        tooltip={"Vertrag hinzufügen"}
        tootlipPosition={"bottom"}
      />
      {showModal && (
        <AdminSubscriptionAdditionModal
          initialMemberId={memberId}
          onHide={() => setShowModal(false)}
          onChanged={onChanged}
          setToastDatas={setToastDatas}
        />
      )}
    </>
  );
};

export default AdminSubscriptionAdditionButton;
