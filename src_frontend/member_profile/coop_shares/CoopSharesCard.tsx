import "dayjs/locale/de";
import React, { useEffect, useState } from "react";
import { Card, Spinner } from "react-bootstrap";
import { CoopApi, CoopShareTransaction } from "../../api-client";
import TapirButton from "../../components/TapirButton.tsx";
import TapirHelpButton from "../../components/TapirHelpButton.tsx";
import TapirToastContainer from "../../components/TapirToastContainer.tsx";
import { useApi } from "../../hooks/useApi.ts";
import { ToastData } from "../../types/ToastData.ts";
import { toApiDate } from "../../utils/apiDate.ts";
import { formatCurrency } from "../../utils/formatCurrency.ts";
import { formatDateNumeric } from "../../utils/formatDateNumeric.ts";
import { handleRequestError } from "../../utils/handleRequestError.ts";
import CoopSharesAdminModal from "./CoopSharesAdminModal.tsx";

interface CoopSharesCardProps {
  memberId: string;
  adminVersion: boolean;
}

const CoopSharesCard: React.FC<CoopSharesCardProps> = ({
  memberId,
  adminVersion,
}) => {
  const coopApi = useApi(CoopApi);
  const [loading, setLoading] = useState(true);
  const [transactions, setTransactions] = useState<CoopShareTransaction[]>([]);
  const [bestellWizardUrl, setBestellWizardUrl] = useState("");
  const [contactEmail, setContactEmail] = useState("");
  const [showAdminModal, setShowAdminModal] = useState(false);
  const [toastDatas, setToastDatas] = useState<ToastData[]>([]);

  useEffect(() => {
    loadShareData();
  }, []);

  function loadShareData() {
    setLoading(true);
    coopApi
      .coopApiGetCoopShareTransactionsRetrieve({ memberId: memberId })
      .then((response) => {
        setTransactions(response.transactions);
        setBestellWizardUrl(response.urlOfBestellWizard);
        setContactEmail(response.contactEmail);
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Geno-Anteile",
          setToastDatas,
        ),
      )
      .finally(() => setLoading(false));
  }

  function getCurrentNumberOfShares(): number {
    return transactions
      .filter((transaction) => transaction.validAt <= toApiDate(new Date()))
      .reduce((sum, transaction) => sum + transaction.quantity, 0);
  }

  function getTransactionIcon(transaction: CoopShareTransaction) {
    switch (transaction.transactionType) {
      case "purchase":
        return "add";
      case "cancellation":
        return "remove";
      case "transfer_in":
        return "login";
      case "transfer_out":
        return "logout";
    }
  }

  function canBuyMoreShares() {
    if (transactions.length === 0) {
      return true;
    }

    for (const transaction of transactions) {
      if (
        transaction.transactionType === "purchase" ||
        transaction.transactionType === "transfer_in"
      ) {
        if (transaction.validAt <= toApiDate(new Date())) {
          return true;
        }
      }
    }

    return false;
  }

  return (
    <>
      <Card style={{ textAlign: "center" }}>
        <Card.Body>
          {loading ? (
            <Spinner />
          ) : (
            <>
              <div className="contract-tile-number">
                <strong>{getCurrentNumberOfShares()}</strong> ×
              </div>
              <strong>Genossenschaftsanteile</strong>
              <hr />
              <small>
                <table style={{ width: "100%" }}>
                  <tbody>
                    {transactions.map((transaction) => (
                      <tr key={transaction.id}>
                        <td>
                          <span
                            className="material-icons"
                            style={{ fontSize: "1em" }}
                          >
                            {getTransactionIcon(transaction)}
                          </span>
                        </td>
                        <td>{formatDateNumeric(transaction.validAt)}</td>
                        <td style={{ textAlign: "right" }}>
                          {formatCurrency(
                            Number.parseInt(transaction.sharePrice) *
                              transaction.quantity,
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </small>
            </>
          )}
        </Card.Body>
        <Card.Footer>
          <div
            className={"d-flex justify-content-end gap-2"}
            style={{ width: "100%" }}
          >
            <TapirHelpButton
              title={"Kündigung"}
              text={
                adminVersion ? (
                  "Das Mitglied kann seine Genossenschaftsanteile nicht selbst kündigen. Das machst du in der Mitgliederliste: Wähle das Mitglied aus und klicke oben auf „Genossenschaftsanteile kündigen“."
                ) : (
                  <>
                    Deine Genossenschaftsanteile kannst du nicht selbst
                    kündigen. Wenn du kündigen möchtest, wende dich bitte an die
                    Verwaltung (
                    <a href={`mailto:${contactEmail}`}>{contactEmail}</a>).
                  </>
                )
              }
            />
            <TapirButton
              variant={"outline-primary"}
              icon={"add"}
              onClick={() => {
                if (adminVersion && transactions.length == 0) {
                  setShowAdminModal(true);
                  return;
                }

                if (!canBuyMoreShares()) {
                  alert(
                    adminVersion
                      ? "Das Mitglied kann weitere Genossenschaftsanteile erst zeichnen, wenn es formal Mitglied der Genossenschaft geworden ist."
                      : "Du kannst weitere Genossenschaftsanteile erst zeichnen, wenn du formal Mitglied der Genossenschaft geworden bist.",
                  );
                  return;
                }
                location.assign(bestellWizardUrl);
              }}
              loading={loading}
            />
          </div>
        </Card.Footer>
      </Card>
      {adminVersion && (
        <CoopSharesAdminModal
          memberId={memberId}
          show={showAdminModal}
          onHide={() => setShowAdminModal(false)}
          bestellWizardUrl={bestellWizardUrl}
          setToastDatas={setToastDatas}
        />
      )}
      <TapirToastContainer
        toastDatas={toastDatas}
        setToastDatas={setToastDatas}
      />
    </>
  );
};

export default CoopSharesCard;
