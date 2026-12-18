import React, { useEffect, useRef, useState } from "react";
import { ButtonGroup, Card } from "react-bootstrap";
import {
  PaymentListConfig,
  PaymentListPage,
  PaymentListRow,
  PaymentsApi,
  PaymentsApiPaymentListRetrieveStatusEnum,
} from "../api-client";
import ConfirmModal from "../components/ConfirmModal.tsx";
import TapirButton from "../components/TapirButton.tsx";
import TapirHelpButton from "../components/TapirHelpButton.tsx";
import TapirToastContainer from "../components/TapirToastContainer.tsx";
import BootstrapPagination from "../components/pagination/BootstrapPagination.tsx";
import { useApi } from "../hooks/useApi.ts";
import { useUrlQueryParams } from "../hooks/useUrlQueryParams.ts";
import { ToastData } from "../types/ToastData.ts";
import { addToast } from "../utils/addToast.ts";
import { handleRequestError } from "../utils/handleRequestError.ts";
import CreditFormModal, { CreditFormValues } from "./CreditFormModal.tsx";
import PaymentListFilterCard from "./PaymentListFilterCard.tsx";
import PaymentListTable from "./PaymentListTable.tsx";
import { PAYMENT_LIST_HELP } from "./helpTexts.ts";

const PAGE_SIZE = 50;

interface PaymentListProps {
  kind: string;
}

const PaymentList: React.FC<PaymentListProps> = ({ kind }) => {
  const api = useApi(PaymentsApi);
  const [params, updateParams] = useUrlQueryParams();
  const [config, setConfig] = useState<PaymentListConfig>();
  const [listPage, setListPage] = useState<PaymentListPage>();
  const [loading, setLoading] = useState(true);
  const [toastDatas, setToastDatas] = useState<ToastData[]>([]);
  const [reloadCount, setReloadCount] = useState(0);
  const [selectedPaymentIds, setSelectedPaymentIds] = useState<Set<string>>(
    new Set(),
  );
  const [creditToEdit, setCreditToEdit] = useState<PaymentListRow>();
  const [creditToDelete, setCreditToDelete] = useState<PaymentListRow>();
  const [creditEditorOpen, setCreditEditorOpen] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);
  const lastSelectedIndex = useRef<number | null>(null);

  const pageIndex = Number(params.get("page") ?? "1") - 1;
  const ordering = params.get("o") ?? undefined;
  const isPayouts = kind === "payouts";
  const selectedRows = (listPage?.results ?? []).filter((row) =>
    selectedPaymentIds.has(row.paymentId),
  );

  const canModifySelectedCredit =
    selectedRows.length === 1 &&
    Boolean(selectedRows[0].credit) &&
    selectedRows[0].status === "OPEN" &&
    !selectedRows[0].exported &&
    !selectedRows[0].hasCreditNote;
  const canMarkSelectedPaid =
    selectedRows.length > 0 &&
    selectedRows.every((row) => Boolean(row.credit) && row.status !== "PAID");

  useEffect(() => {
    const loadConfig = isPayouts
      ? api.paymentsApiPaymentListConfigPayoutsRetrieve()
      : api.paymentsApiPaymentListConfigRetrieve();
    loadConfig
      .then(setConfig)
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Einstellungen",
          setToastDatas,
        ),
      );
  }, [api, isPayouts]);

  useEffect(() => {
    const localController = new AbortController();
    setLoading(true);
    setSelectedPaymentIds(new Set());
    lastSelectedIndex.current = null;

    const request = {
      limit: PAGE_SIZE,
      offset: pageIndex * PAGE_SIZE,
      o: ordering,
      search: params.get("search") ?? undefined,
      member: params.get("member") ?? undefined,
      period: params.get("period") ?? undefined,
      month: params.get("month") ? Number(params.get("month")) : undefined,
      year: params.get("year") ? Number(params.get("year")) : undefined,
      status: (params.get("status") ?? undefined) as
        PaymentsApiPaymentListRetrieveStatusEnum | undefined,
      type: params.get("type") ?? undefined,
    };
    const loadPage = isPayouts
      ? api.paymentsApiPaymentListPayoutsRetrieve(request, {
          signal: localController.signal,
        })
      : api.paymentsApiPaymentListRetrieve(request, {
          signal: localController.signal,
        });

    loadPage
      .then((page) => {
        setListPage(page);
        setLoading(false);
      })
      .catch((error) => {
        if (error.cause?.name === "AbortError") return;
        handleRequestError(
          error,
          "Fehler beim Laden der Zahlungen",
          setToastDatas,
        );
        setLoading(false);
      });

    return () => localController.abort();
  }, [api, params, pageIndex, ordering, reloadCount, isPayouts]);

  function reloadList() {
    setReloadCount((count) => count + 1);
  }

  function updateFilters(changes: Record<string, string | undefined>) {
    updateParams({ ...changes, page: undefined });
  }

  function goToPage(newPageIndex: number) {
    updateParams({
      page: newPageIndex > 0 ? String(newPageIndex + 1) : undefined,
    });
  }

  function toggleRow(paymentId: string) {
    setSelectedPaymentIds((previous) => {
      const next = new Set(previous);
      if (next.has(paymentId)) {
        next.delete(paymentId);
      } else {
        next.add(paymentId);
      }
      return next;
    });
  }

  function toggleSelectAll(checked: boolean) {
    setSelectedPaymentIds(
      checked
        ? new Set((listPage?.results ?? []).map((row) => row.paymentId))
        : new Set(),
    );
  }

  function handleRowClicked(
    event: React.MouseEvent<HTMLTableRowElement>,
    index: number,
  ) {
    const rows = listPage?.results ?? [];
    const row = rows[index];
    if (!row) return;
    if (
      event.target instanceof HTMLElement &&
      (event.target.closest("a") ||
        event.target.closest("button") ||
        event.target.closest("input"))
    ) {
      return;
    }

    if (event.shiftKey && lastSelectedIndex.current !== null) {
      const start = Math.min(lastSelectedIndex.current, index);
      const end = Math.max(lastSelectedIndex.current, index);
      setSelectedPaymentIds((previous) => {
        const next = new Set(previous);
        for (let i = start; i <= end; i += 1) {
          next.add(rows[i].paymentId);
        }
        return next;
      });
    } else if (event.ctrlKey || event.metaKey) {
      toggleRow(row.paymentId);
    } else if (selectedPaymentIds.has(row.paymentId)) {
      setSelectedPaymentIds(new Set());
    } else {
      setSelectedPaymentIds(new Set([row.paymentId]));
    }
    lastSelectedIndex.current = index;
  }

  function buildExportUrl() {
    const exportParams = new URLSearchParams(params);
    exportParams.delete("page");
    return isPayouts
      ? `/payments/payment_transaction_list/payouts?${exportParams.toString()}`
      : `/payments/payment_transaction_list?${exportParams.toString()}`;
  }

  function showSuccess(title: string) {
    addToast(
      { title: title, variant: "success", id: `${Date.now()}-${title}` },
      setToastDatas,
    );
  }

  function markSelectedPaid() {
    const creditIds = selectedRows
      .map((row) => row.credit?.id)
      .filter((id): id is string => Boolean(id));
    if (creditIds.length === 0) return;
    setActionLoading(true);
    api
      .paymentsApiMemberCreditMarkPaidCreate({
        memberCreditMarkPaidRequest: { creditIds: creditIds },
      })
      .then(() => {
        showSuccess("Die Auszahlungen wurden als bezahlt markiert.");
        reloadList();
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Die Gutschriften konnten nicht als bezahlt markiert werden",
          setToastDatas,
        ),
      )
      .finally(() => setActionLoading(false));
  }

  function deleteCredit() {
    if (!creditToDelete?.credit) return;
    setActionLoading(true);
    api
      .paymentsApiMemberCreditDeleteCreate({
        memberCreditDeleteRequest: { creditId: creditToDelete.credit.id },
      })
      .then(() => {
        showSuccess("Die Gutschrift wurde gelöscht.");
        setCreditToDelete(undefined);
        reloadList();
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Die Gutschrift konnte nicht gelöscht werden",
          setToastDatas,
        ),
      )
      .finally(() => setActionLoading(false));
  }

  function saveCredit(values: CreditFormValues, creditId: string | undefined) {
    setActionLoading(true);
    const request = creditId
      ? api.paymentsApiMemberCreditUpdateCreate({
          memberCreditUpdateRequest: { ...values, creditId: creditId },
        })
      : api.paymentsApiMemberCreditCreateCreate({
          memberCreditCreateRequest: values,
        });
    request
      .then(() => {
        showSuccess(
          creditId
            ? "Die Gutschrift wurde gespeichert."
            : "Die Gutschrift wurde erstellt.",
        );
        setCreditEditorOpen(false);
        reloadList();
      })
      .catch((error) =>
        handleRequestError(
          error,
          creditId
            ? "Die Gutschrift konnte nicht gespeichert werden"
            : "Die Gutschrift konnte nicht erstellt werden",
          setToastDatas,
        ),
      )
      .finally(() => setActionLoading(false));
  }

  function openCreateCredit() {
    setCreditToEdit(undefined);
    setCreditEditorOpen(true);
  }

  function openEditCredit() {
    const row = selectedRows[0];
    if (!row?.credit) return;
    setCreditToEdit(row);
    setCreditEditorOpen(true);
  }

  const helpText = isPayouts
    ? PAYMENT_LIST_HELP.payouts
    : PAYMENT_LIST_HELP.payments;
  const countLabel = isPayouts ? "Auszahlungen" : "Zahlungen";
  const sumLabel = isPayouts ? "Auszahlungsbetrag" : "Zahlungsbetrag";
  const sum = isPayouts ? listPage?.payoutSum : listPage?.paymentSum;

  return (
    <>
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "5fr 1fr",
          gap: "1em",
        }}
      >
        <Card className={"mt-3"}>
          <Card.Header
            className={
              "d-flex flex-wrap justify-content-between align-items-center gap-2"
            }
          >
            <span
              style={{
                display: "flex",
                flexDirection: "column",
                alignItems: "flex-start",
              }}
            >
              <h4 className={"mb-0 d-flex align-items-center gap-2"}>
                {listPage ? `${listPage.count} ${countLabel}` : countLabel}
                <TapirHelpButton text={helpText} />
              </h4>
              <small className={"text-muted"}>
                {sumLabel}:{" "}
                {sum === undefined
                  ? ""
                  : `${Number(sum).toLocaleString("de-DE", {
                      minimumFractionDigits: 2,
                      maximumFractionDigits: 2,
                    })} €`}
              </small>
            </span>
            <div
              className={"d-flex flex-wrap justify-content-end gap-3 ms-auto"}
            >
              {isPayouts && (
                <ButtonGroup>
                  <TapirButton
                    variant={"outline-success"}
                    icon={"redeem"}
                    onClick={openCreateCredit}
                    tooltip={"Gutschrift erstellen"}
                    tootlipPosition={"bottom"}
                  />
                  <TapirButton
                    variant={"outline-primary"}
                    icon={"task_alt"}
                    onClick={markSelectedPaid}
                    disabled={!canMarkSelectedPaid || actionLoading}
                    tooltip={"Ausgewählte Auszahlungen als bezahlt markieren"}
                    tootlipPosition={"bottom"}
                  />
                  <TapirButton
                    variant={"outline-primary"}
                    icon={"edit"}
                    onClick={openEditCredit}
                    disabled={!canModifySelectedCredit || actionLoading}
                    tooltip={"Ausgewählte Gutschrift bearbeiten"}
                    tootlipPosition={"bottom"}
                  />
                </ButtonGroup>
              )}
              <ButtonGroup>
                {isPayouts && (
                  <TapirButton
                    variant={"outline-danger"}
                    icon={"delete"}
                    onClick={() => setCreditToDelete(selectedRows[0])}
                    disabled={!canModifySelectedCredit || actionLoading}
                    tooltip={"Ausgewählte Gutschrift löschen"}
                    tootlipPosition={"bottom"}
                  />
                )}
                <TapirButton
                  variant={"outline-secondary"}
                  icon={"receipt_long"}
                  href={buildExportUrl()}
                  tooltip={
                    isPayouts
                      ? "Zu den Überweisungen (Export-Ebene)"
                      : "Zu den Lastschriften (Export-Ebene)"
                  }
                  tootlipPosition={"bottom"}
                />
              </ButtonGroup>
            </div>
          </Card.Header>
          <Card.Body
            className={"p-0"}
            style={{ height: "calc(100vh - 14em)", overflow: "scroll" }}
          >
            <PaymentListTable
              rows={listPage?.results ?? []}
              loading={loading}
              nbPlaceholderRows={listPage?.results.length || PAGE_SIZE}
              kind={kind}
              invoicesEnabled={listPage?.invoicesEnabled ?? false}
              ordering={ordering}
              setOrdering={(newOrdering) => updateFilters({ o: newOrdering })}
              selectedPaymentIds={selectedPaymentIds}
              onToggleSelectAll={toggleSelectAll}
              onToggleRow={toggleRow}
              onRowClicked={handleRowClicked}
            />
          </Card.Body>
          {listPage && listPage.count > PAGE_SIZE && (
            <Card.Footer className={"d-flex justify-content-center"}>
              <BootstrapPagination
                pageSize={PAGE_SIZE}
                itemCount={listPage.count}
                currentPage={pageIndex}
                goToPage={goToPage}
              />
            </Card.Footer>
          )}
        </Card>
        {config && (
          <PaymentListFilterCard
            config={config}
            params={params}
            updateFilters={updateFilters}
          />
        )}
      </div>
      {config && (
        <CreditFormModal
          open={creditEditorOpen}
          onClose={() => setCreditEditorOpen(false)}
          onSave={(values) => saveCredit(values, creditToEdit?.credit?.id)}
          config={config}
          existingCredit={creditToEdit?.credit ?? undefined}
          loading={actionLoading}
        />
      )}
      <ConfirmModal
        open={creditToDelete !== undefined}
        title={"Gutschrift löschen"}
        message={
          creditToDelete?.credit
            ? `Gutschrift über ${Number(
                creditToDelete.credit.amount,
              ).toLocaleString("de-DE", {
                minimumFractionDigits: 2,
                maximumFractionDigits: 2,
              })} € wirklich löschen?`
            : ""
        }
        confirmButtonText={"Löschen"}
        confirmButtonIcon={"delete"}
        confirmButtonVariant={"danger"}
        onConfirm={deleteCredit}
        onCancel={() => setCreditToDelete(undefined)}
        loading={actionLoading}
      />
      <TapirToastContainer
        toastDatas={toastDatas}
        setToastDatas={setToastDatas}
      />
    </>
  );
};

export default PaymentList;
