import React, { useEffect, useState } from "react";
import { Card, Table } from "react-bootstrap";
import { PaymentsApi, PaymentTransaction } from "../api-client";
import BootstrapPagination from "../components/pagination/BootstrapPagination.tsx";
import PlaceholderTableRows from "../components/PlaceholderTableRows.tsx";
import TapirButton from "../components/TapirButton.tsx";
import TapirHelpButton from "../components/TapirHelpButton.tsx";
import TapirToastContainer from "../components/TapirToastContainer.tsx";
import { useApi } from "../hooks/useApi.ts";
import { ToastData } from "../types/ToastData.ts";
import { handleRequestError } from "../utils/handleRequestError.ts";
import { DEFAULT_PAGE_SIZE } from "../utils/pagination.ts";
import MembersNeedingBankingDataButton from "./MembersNeedingBankingDataButton.tsx";
import PaymentExportExclusionOverviewButton from "./PaymentExportExclusionOverviewButton.tsx";
import PaymentTransactionDetailsModal from "./PaymentTransactionDetailsModal.tsx";
import PaymentTransactionTable from "./PaymentTransactionTable.tsx";
import RebuildSubscriptionPaymentsModal from "./RebuildSubscriptionPaymentsModal.tsx";

interface PaymentTransactionsBaseProps {
  paymentExportExclusionEnabled: boolean;
  /** "direct_debit" (Lastschriften, PAIN 008) or "payout" (Überweisungen, PAIN 001). */
  kind: string;
  /** DEBUG mode: the rebuild action is a development tool and stays hidden in production. */
  debug: boolean;
}

const PaymentTransactionsBase: React.FC<PaymentTransactionsBaseProps> = ({
  paymentExportExclusionEnabled,
  kind,
  debug,
}) => {
  const api = useApi(PaymentsApi);
  const [toastDatas, setToastDatas] = useState<ToastData[]>([]);
  const [currentPage, setCurrentPage] = useState(0);
  const [totalNumberOfTransactions, setTotalNumberOfTransactions] = useState(0);
  const [loading, setLoading] = useState(true);
  const [transactions, setTransactions] = useState<PaymentTransaction[]>([]);
  const [selectedTransaction, setSelectedTransaction] = useState<
    PaymentTransaction | undefined
  >(undefined);
  const [showRebuildModal, setShowRebuildModal] = useState(false);

  useEffect(() => {
    loadData();
  }, [currentPage, kind]);

  function loadData() {
    api
      .paymentsPaymentTransactionsList({
        kind,
        limit: DEFAULT_PAGE_SIZE,
        offset: currentPage * DEFAULT_PAGE_SIZE,
      })
      .then((response) => {
        setTransactions(response.results);
        setTotalNumberOfTransactions(response.count);
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Zahlungstransaktionen",
          setToastDatas,
        ),
      )
      .finally(() => setLoading(false));
  }

  const isDirectDebit = kind === "direct_debit";
  const helpText = isDirectDebit
    ? "Die Liste zeigt die erstellten SEPA-Lastschrift-Exporte (PAIN 008), einen Eintrag pro Monat und Typ, mit Anzahl und Betrag der Zahlungen sowie den ausgeschlossenen Zahlungen. Pro Export lassen sich die Details sowie die CSV- und XML-Datei herunterladen. Das ist die Export-Ebene hinter den Zahlungen."
    : "Die Liste zeigt die erstellten SEPA-Überweisungs-Exporte (PAIN 001) für die Auszahlungen von Gutschriften, einen Eintrag pro Monat und Typ, mit Anzahl und Betrag sowie den ausgeschlossenen Zahlungen. Pro Export lassen sich die Details sowie die CSV- und XML-Datei herunterladen. Das ist die Export-Ebene hinter den Auszahlungen.";

  return (
    <>
      <Card className={"mt-4"}>
        <Card.Header>
          <div
            className={"d-flex justify-content-between align-items-center mb-0"}
          >
            <div className={"d-flex flex-column align-items-start"}>
              <h5 className={"mb-0 d-flex align-items-center gap-2 flex-wrap"}>
                {isDirectDebit ? "Lastschriften" : "Überweisungen"}
                <TapirHelpButton
                  text={helpText}
                  icon={"help_outline"}
                  buttonSize={"sm"}
                />
              </h5>
              <small className={"text-muted"}>
                {totalNumberOfTransactions} Transaktionen
              </small>
            </div>
            <div className={"d-flex gap-2"}>
              <MembersNeedingBankingDataButton setToastDatas={setToastDatas} />
              {paymentExportExclusionEnabled && (
                <PaymentExportExclusionOverviewButton
                  setToastDatas={setToastDatas}
                />
              )}
              {debug && (
                <TapirButton
                  variant={"outline-primary"}
                  text={"Zahlungen neu erzeugen"}
                  icon={"redo"}
                  onClick={() => setShowRebuildModal(true)}
                />
              )}
            </div>
          </div>
        </Card.Header>
        <Card.Body>
          {loading ? (
            <Table responsive hover bordered>
              <tbody>
                <PlaceholderTableRows nbRows={10} nbColumns={6} size={"lg"} />
              </tbody>
            </Table>
          ) : (
            <PaymentTransactionTable
              transactions={transactions}
              setSelectedTransaction={setSelectedTransaction}
            />
          )}
        </Card.Body>
        <Card.Footer>
          <div
            className={"d-flex justify-content-center"}
            style={{ width: "100%" }}
          >
            <BootstrapPagination
              currentPage={currentPage}
              pageSize={DEFAULT_PAGE_SIZE}
              itemCount={totalNumberOfTransactions}
              goToPage={setCurrentPage}
            />
          </div>
        </Card.Footer>
      </Card>
      {selectedTransaction && (
        <PaymentTransactionDetailsModal
          transaction={selectedTransaction}
          onHide={() => setSelectedTransaction(undefined)}
          setToastDatas={setToastDatas}
        />
      )}
      {debug && (
        <RebuildSubscriptionPaymentsModal
          show={showRebuildModal}
          onHide={() => setShowRebuildModal(false)}
          setToastDatas={setToastDatas}
          afterRebuild={loadData}
        />
      )}
      <TapirToastContainer
        toastDatas={toastDatas}
        setToastDatas={setToastDatas}
      />
    </>
  );
};

export default PaymentTransactionsBase;
