import React, { useEffect, useState } from "react";
import { Modal, Spinner } from "react-bootstrap";
import { CoreApi, SubscriptionManagementData } from "../api-client";
import TapirButton from "../components/TapirButton.tsx";
import TapirToastContainer from "../components/TapirToastContainer.tsx";
import { useApi } from "../hooks/useApi.ts";
import MailingListsCard from "../member_profile/mailing_lists/MailingListsCard.tsx";
import { ToastData } from "../types/ToastData.ts";
import { handleRequestError } from "../utils/handleRequestError.ts";
import SubscriptionManagementExternalCard from "./SubscriptionManagementExternalCard.tsx";
import SubscriptionManagementExtraCard from "./SubscriptionManagementExtraCard.tsx";
import SubscriptionManagementMailCategoriesCard from "./SubscriptionManagementMailCategoriesCard.tsx";

type Removal = "extra" | "external";

interface SubscriptionManagementProps {
  token: string;
}

const SubscriptionManagement: React.FC<SubscriptionManagementProps> = ({
  token,
}) => {
  const api = useApi(CoreApi);
  const [data, setData] = useState<SubscriptionManagementData>();
  const [saving, setSaving] = useState(false);
  const [pendingRemoval, setPendingRemoval] = useState<Removal>();
  const [toastDatas, setToastDatas] = useState<ToastData[]>([]);

  useEffect(() => {
    loadData();
  }, []);

  function loadData() {
    api
      .coreApiSubscriptionManagementDataRetrieve({ token: token })
      .then(setData)
      .catch((error) =>
        handleRequestError(error, "Fehler beim Laden der Abos", setToastDatas),
      );
  }

  function runAndReload(promise: Promise<unknown>, errorMessage: string) {
    setSaving(true);
    promise
      .then(loadData)
      .catch((error) => handleRequestError(error, errorMessage, setToastDatas))
      .finally(() => {
        setSaving(false);
        setPendingRemoval(undefined);
      });
  }

  function onSaveExtraCategories(categoriesRegisteredTo: {
    [key: string]: boolean;
  }) {
    runAndReload(
      api.coreApiSubscriptionManagementExtraCategoriesCreate({
        subscriptionManagementCategoriesRequestRequest: {
          token: token,
          categoriesRegisteredTo: categoriesRegisteredTo,
        },
      }),
      "Fehler beim Speichern der Mail-Abos",
    );
  }

  function onSaveExternal(
    firstName: string,
    categoriesRegisteredTo: { [key: string]: boolean },
  ) {
    runAndReload(
      api.coreApiSubscriptionManagementExternalCreate({
        subscriptionManagementExternalRequestRequest: {
          token: token,
          firstName: firstName,
          categoriesRegisteredTo: categoriesRegisteredTo,
        },
      }),
      "Fehler beim Speichern der Newsletter-Abos",
    );
  }

  function onConfirmRemoval() {
    if (pendingRemoval === "extra") {
      runAndReload(
        api.coreApiSubscriptionManagementExtraDestroy({ token: token }),
        "Fehler beim Entfernen der zusätzlichen E-Mail-Adresse",
      );
    } else {
      runAndReload(
        api.coreApiSubscriptionManagementExternalDestroy({ token: token }),
        "Fehler beim Abmelden",
      );
    }
  }

  function buildMailingListRequest(listName: string) {
    return {
      subscriptionManagementMailingListRequestRequest: {
        token: token,
        listName: listName,
      },
    };
  }

  function buildMailingListsCard() {
    if (!data?.mailingLists || data.mailingLists.nbAvailableLists === 0) {
      return null;
    }

    return (
      <MailingListsCard
        addressLabel={"dieser Adresse"}
        loadSummary={() =>
          api
            .coreApiSubscriptionManagementDataRetrieve({ token: token })
            .then((response) => response.mailingLists!)
        }
        loadAllLists={() =>
          api.coreApiSubscriptionManagementMailingListDataRetrieve({
            token: token,
          })
        }
        subscribe={(listName) =>
          api.coreApiSubscriptionManagementMailingListSubscribeCreate(
            buildMailingListRequest(listName),
          )
        }
        unsubscribe={(listName) =>
          api.coreApiSubscriptionManagementMailingListUnsubscribeCreate(
            buildMailingListRequest(listName),
          )
        }
        acceptInvitation={(listName) =>
          api.coreApiSubscriptionManagementMailingListAcceptInvitationCreate(
            buildMailingListRequest(listName),
          )
        }
        rejectInvitation={(listName) =>
          api.coreApiSubscriptionManagementMailingListRejectInvitationCreate(
            buildMailingListRequest(listName),
          )
        }
        setToastDatas={setToastDatas}
      />
    );
  }

  function buildRemovalText() {
    if (pendingRemoval === "extra") {
      if (data?.external) {
        return `Diese Adresse bekommt dann keine Mails mehr über ${data.extra?.memberFirstName}. Newsletter und Mailing-Listen bleiben bestehen.`;
      }
      return `Diese Adresse bekommt dann keine Mails mehr über ${data?.extra?.memberFirstName} und wird von allen Mailing-Listen abgemeldet.`;
    }
    return "Diese Adresse bekommt dann keinen Newsletter mehr und wird von allen Mailing-Listen abgemeldet.";
  }

  if (data === undefined) {
    return (
      <>
        <Spinner />
        <TapirToastContainer
          toastDatas={toastDatas}
          setToastDatas={setToastDatas}
        />
      </>
    );
  }

  const hasNothingToManage =
    !data.extra &&
    !data.external &&
    (!data.mailingLists || data.mailingLists.nbAvailableLists === 0);

  return (
    <>
      <div className={"d-flex flex-column gap-3"}>
        {hasNothingToManage && (
          <p>Für diese Adresse gibt es nichts zu verwalten.</p>
        )}

        {data.extra && (
          <SubscriptionManagementExtraCard
            extra={data.extra}
            alsoExternal={data.external !== null}
            onRemove={() => setPendingRemoval("extra")}
          />
        )}
        {data.external && (
          <SubscriptionManagementExternalCard
            external={data.external}
            saving={saving}
            extraMemberFirstName={data.extra?.memberFirstName}
            onSave={onSaveExternal}
            onRemove={() => setPendingRemoval("external")}
          />
        )}
        {data.extra && (data.extra.categories ?? []).length > 0 && (
          <SubscriptionManagementMailCategoriesCard
            extra={data.extra}
            saving={false}
            onSave={onSaveExtraCategories}
          />
        )}
        {buildMailingListsCard()}
      </div>
      <Modal
        show={pendingRemoval !== undefined}
        onHide={() => setPendingRemoval(undefined)}
        centered
      >
        <Modal.Header closeButton>
          <h5 className={"mb-0"}>
            {pendingRemoval === "extra"
              ? "Wirklich von allen E-Mails abmelden?"
              : "Wirklich entfernen?"}
          </h5>
        </Modal.Header>
        <Modal.Body>{buildRemovalText()}</Modal.Body>
        <Modal.Footer>
          <TapirButton
            variant={"outline-secondary"}
            text={"Abbrechen"}
            onClick={() => setPendingRemoval(undefined)}
          />
          <TapirButton
            variant={"danger"}
            text={pendingRemoval === "extra" ? "Abmelden" : "Entfernen"}
            onClick={onConfirmRemoval}
            loading={saving}
          />
        </Modal.Footer>
      </Modal>
      <TapirToastContainer
        toastDatas={toastDatas}
        setToastDatas={setToastDatas}
      />
    </>
  );
};

export default SubscriptionManagement;
