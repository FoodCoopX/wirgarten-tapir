import "dayjs/locale/de";
import React, { useEffect, useState } from "react";
import { Card, Spinner } from "react-bootstrap";
import { v4 as uuidv4 } from "uuid";
import { CoreApi, type MailCategory, ModeEnum } from "../../api-client";
import TapirButton from "../../components/TapirButton.tsx";
import TapirHelpButton from "../../components/TapirHelpButton.tsx";
import TapirToastContainer from "../../components/TapirToastContainer.tsx";
import { useApi } from "../../hooks/useApi.ts";
import { ToastData } from "../../types/ToastData.ts";
import { addToast } from "../../utils/addToast.ts";
import { handleRequestError } from "../../utils/handleRequestError.ts";
import MemberExtraEmailsModal from "../personal_data/MemberExtraEmailsModal.tsx";
import MailCategoryCheckboxes from "./MailCategoryCheckboxes.tsx";

interface MemberMailCategoryModalProps {
  memberId: string;
  adminVersion: boolean;
}

const MemberMailCategoryCard: React.FC<MemberMailCategoryModalProps> = ({
  memberId,
  adminVersion,
}) => {
  const api = useApi(CoreApi);
  const [categories, setCategories] = useState<MailCategory[]>([]);
  const [categoriesRegisteredTo, setCategoriesRegisteredTo] = useState<{
    [key: string]: boolean;
  }>({});
  const [dataLoading, setDataLoading] = useState(true);
  const [saveLoading, setSaveLoading] = useState(false);
  const [showModal, setShowModal] = useState(false);
  const [toastDatas, setToastDatas] = useState<ToastData[]>([]);

  useEffect(() => {
    loadData();
  }, []);

  function loadData() {
    setDataLoading(true);
    api
      .coreApiMemberMailCategoryDataRetrieve({ memberId: memberId })
      .then((data) => {
        setCategories(data.categories);
        setCategoriesRegisteredTo(data.categoriesRegisteredTo);
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Mail-Abos",
          setToastDatas,
        ),
      )
      .finally(() => setDataLoading(false));
  }

  function onSave() {
    setSaveLoading(true);

    api
      .coreApiMemberMailCategoryDataCreate({
        memberMailCategoryRequestRequest: {
          memberId: memberId,
          categoriesRegisteredTo: categoriesRegisteredTo,
        },
      })
      .then(() =>
        addToast(
          {
            id: uuidv4(),
            variant: "success",
            title: "Gespeichert",
            message: adminVersion
              ? "Die Mail-Abos des Mitglieds wurden aktualisiert."
              : "Deine Mail-Abos wurden aktualisiert.",
          },
          setToastDatas,
        ),
      )
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Speichern der Mail-Abos",
          setToastDatas,
        ),
      )
      .finally(() => {
        setSaveLoading(false);
        loadData();
      });
  }

  function buildHelpText() {
    const hasLockedCategory = categories.some(
      (category) => category.mode === ModeEnum.AlwaysOn,
    );

    if (adminVersion) {
      return (
        <>
          <p>Hier stellst du ein, welche Mails das Mitglied bekommt.</p>
          {hasLockedCategory && (
            <p>
              Graue Häkchen sind Pflicht-Kategorien. Das kannst du unter
              „E-Mail“ {">"} „Kategorien verwalten“ ändern.
            </p>
          )}
          <p className={"mb-0"}>
            Persönliche Mails, z. B. zu Verträgen, bekommt das Mitglied
            unabhängig von dieser Auswahl.
          </p>
        </>
      );
    }

    return (
      <>
        <p>
          Wähle aus, welche Mails du bekommen möchtest, und klicke dann auf
          „Speichern“.
        </p>
        {hasLockedCategory && (
          <p>
            Graue Häkchen kannst du nicht ändern, diese Mails bekommst du immer.
          </p>
        )}
        <p className={"mb-0"}>
          Persönliche Mails, z. B. zu deinen Verträgen, bekommst du unabhängig
          von dieser Auswahl.
        </p>
      </>
    );
  }

  return (
    <>
      <Card>
        <Card.Header>
          <span
            className={
              "d-flex flex-row justify-content-between align-items-center"
            }
          >
            <h5 className={"mb-0"}>Mail-Abos</h5>
            {categories.length > 0 && (
              <TapirHelpButton text={buildHelpText()} />
            )}
          </span>
        </Card.Header>
        <Card.Body>
          {dataLoading ? (
            <Spinner />
          ) : (
            <MailCategoryCheckboxes
              categories={categories}
              categoriesRegisteredTo={categoriesRegisteredTo}
              setCategoriesRegisteredTo={setCategoriesRegisteredTo}
              alwaysOnIsLocked={true}
            />
          )}
        </Card.Body>
        <Card.Footer>
          <span className={"d-flex flex-row justify-content-end"}>
            <TapirButton
              variant={"primary"}
              text={"Speichern"}
              icon={"save"}
              onClick={onSave}
              loading={saveLoading}
              disabled={categories.length === 0}
            />
          </span>
        </Card.Footer>
      </Card>
      <MemberExtraEmailsModal
        memberId={memberId}
        onHide={() => setShowModal(false)}
        show={showModal}
        setToastDatas={setToastDatas}
      />
      <TapirToastContainer
        toastDatas={toastDatas}
        setToastDatas={setToastDatas}
      />
    </>
  );
};

export default MemberMailCategoryCard;
