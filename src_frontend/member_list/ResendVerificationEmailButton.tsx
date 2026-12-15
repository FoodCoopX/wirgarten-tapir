import React, { useState } from "react";
import { v4 as uuidv4 } from "uuid";
import { AccountsApi } from "../api-client";
import ConfirmModal from "../components/ConfirmModal.tsx";
import TapirButton from "../components/TapirButton.tsx";
import { useApi } from "../hooks/useApi.ts";
import { ToastData } from "../types/ToastData.ts";
import { addToast } from "../utils/addToast.ts";
import { handleRequestError } from "../utils/handleRequestError.ts";

interface ResendVerificationEmailButtonProps {
  memberId: string | undefined;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
}

const ResendVerificationEmailButton: React.FC<
  ResendVerificationEmailButtonProps
> = ({ memberId, setToastDatas }) => {
  const accountsApi = useApi(AccountsApi);
  const [showModal, setShowModal] = useState(false);
  const [loading, setLoading] = useState(false);

  function send() {
    if (!memberId) return;

    setLoading(true);
    accountsApi
      .accountsApiResendVerificationEmailCreate({ memberId: memberId })
      .then(() => {
        setShowModal(false);
        addToast(
          {
            title: "Verifizierungs-Email erfolgreich versendet!",
            variant: "success",
            id: uuidv4(),
          },
          setToastDatas,
        );
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Versenden der Verifizierungs-Email",
          setToastDatas,
        ),
      )
      .finally(() => setLoading(false));
  }

  return (
    <>
      <TapirButton
        icon={"mark_email_read"}
        variant={"outline-primary"}
        onClick={() => setShowModal(true)}
        disabled={!memberId}
        tooltip={
          "Email Verifizierungslink erneut senden (z. B. wenn die erste Mail nicht angekommen ist)"
        }
        tootlipPosition={"bottom"}
      />
      <ConfirmModal
        open={showModal}
        title={"Verifizierungs-Email erneut senden"}
        message={
          <>
            <p>
              Das Mitglied erhält eine E-Mail mit einem Verifizierungslink an
              die aktuell hinterlegte E-Mail-Adresse. Über diesen Link bestätigt
              es die Adresse und schließt die Aktivierung seines Benutzerkontos
              ab.
            </p>
            <p>
              <strong>Wann ist das nötig?</strong> Wenn in der Spalte „Email“
              das Warnsymbol „Nicht verifiziert!“ angezeigt wird und das
              Mitglied die ursprüngliche Mail nicht erhalten oder den Link nicht
              genutzt hat.
            </p>
            <p>
              <strong>Falsche E-Mail-Adresse?</strong> Korrigiere sie zuerst im
              Mitgliederbereich des Mitglieds. Solange die Adresse noch nicht
              verifiziert ist, wird sie sofort übernommen und automatisch ein
              neuer Link an die korrigierte Adresse verschickt. Diesen Button
              brauchst du dann nur, falls auch diese Mail nicht ankommt.
            </p>
            <p className={"mb-0"}>
              Möchtest du die Verifizierungs-Email jetzt an dieses Mitglied
              senden?
            </p>
          </>
        }
        confirmButtonText={"Mail erneut senden"}
        confirmButtonVariant={"primary"}
        confirmButtonIcon={"send"}
        onConfirm={send}
        onCancel={() => setShowModal(false)}
        loading={loading}
      />
    </>
  );
};

export default ResendVerificationEmailButton;
