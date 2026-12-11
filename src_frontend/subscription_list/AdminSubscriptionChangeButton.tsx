import React, { useState } from "react";
import TapirButton from "../components/TapirButton.tsx";
import { ToastData } from "../types/ToastData.ts";
import AdminSubscriptionChangeModal from "./AdminSubscriptionChangeModal.tsx";

interface AdminSubscriptionChangeButtonProps {
  memberId: string | undefined;
  onChanged: () => void;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
}

const AdminSubscriptionChangeButton: React.FC<
  AdminSubscriptionChangeButtonProps
> = ({ memberId, onChanged, setToastDatas }) => {
  const [showModal, setShowModal] = useState(false);

  return (
    <>
      <TapirButton
        icon={"edit_note"}
        variant={"outline-primary"}
        onClick={() => setShowModal(true)}
        tooltip={"Anteilsgröße zu einem bestimmten Datum verändern"}
        tootlipPosition={"bottom"}
      />
      {showModal && (
        <AdminSubscriptionChangeModal
          initialMemberId={memberId}
          onHide={() => setShowModal(false)}
          onChanged={onChanged}
          setToastDatas={setToastDatas}
        />
      )}
    </>
  );
};

export default AdminSubscriptionChangeButton;
