import React, { useEffect, useRef, useState } from "react";
import { ButtonGroup, Card } from "react-bootstrap";
import {
  InvoiceAdminListConfig,
  InvoiceAdminListPage,
  InvoicesApi,
  ResponseError,
} from "../api-client";
import TapirButton from "../components/TapirButton.tsx";
import TapirHelpButton from "../components/TapirHelpButton.tsx";
import TapirToastContainer from "../components/TapirToastContainer.tsx";
import BootstrapPagination from "../components/pagination/BootstrapPagination.tsx";
import { useApi } from "../hooks/useApi.ts";
import { useUrlQueryParams } from "../hooks/useUrlQueryParams.ts";
import { ToastData } from "../types/ToastData.ts";
import { addToast } from "../utils/addToast.ts";
import { formatCurrency } from "../utils/formatCurrency.ts";
import { handleRequestError } from "../utils/handleRequestError.ts";
import InvoiceActionModal, { InvoiceAction } from "./InvoiceActionModal.tsx";
import InvoiceAdminListFilterCard from "./InvoiceAdminListFilterCard.tsx";
import InvoiceAdminListTable from "./InvoiceAdminListTable.tsx";
import { INVOICE_ERROR_MESSAGES, INVOICE_LIST_HELP } from "./helpTexts.ts";

const PAGE_SIZE = 50;

interface InvoiceAdminListProps {
  preset: string;
}

const InvoiceAdminList: React.FC<InvoiceAdminListProps> = ({ preset }) => {
  const api = useApi(InvoicesApi);
  const [params, updateParams] = useUrlQueryParams();
  const [config, setConfig] = useState<InvoiceAdminListConfig>();
  const [listPage, setListPage] = useState<InvoiceAdminListPage>();
  const [loading, setLoading] = useState(true);
  const [toastDatas, setToastDatas] = useState<ToastData[]>([]);
  const [reloadCount, setReloadCount] = useState(0);
  const [selectedInvoiceIds, setSelectedInvoiceIds] = useState<Set<string>>(
    new Set(),
  );
  const [actionModalOpen, setActionModalOpen] = useState(false);
  const [actionError, setActionError] = useState<string>();
  const [actionLoading, setActionLoading] = useState(false);
  const lastSelectedIndex = useRef<number | null>(null);

  const pageIndex = Number(params.get("page") ?? "1") - 1;
  const ordering = params.get("o") ?? undefined;
  const isCreditNotes = preset === "credit_notes";
  const selectedRows = (listPage?.results ?? []).filter((row) =>
    selectedInvoiceIds.has(row.invoiceId),
  );
  // The list itself needs payments.view, the actions need payments.manage.
  const canManage = config?.canManage ?? false;
  const canSend =
    canManage &&
    selectedRows.length > 0 &&
    selectedRows.every((row) => row.mailable);
  const canDelete =
    canManage &&
    selectedRows.length > 0 &&
    selectedRows.every((row) => row.deletable);
  const canCancel =
    canManage &&
    selectedRows.length > 0 &&
    selectedRows.every((row) => row.cancellable);
  const canReissue =
    canManage &&
    selectedRows.length > 0 &&
    selectedRows.every((row) => row.reissuable);
  const canOpenActionModal = canDelete || canCancel || canReissue;

  useEffect(() => {
    const loadConfig = isCreditNotes
      ? api.invoicesAdminCreditNotesApiConfigRetrieve()
      : api.invoicesAdminApiConfigRetrieve();
    loadConfig
      .then(setConfig)
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Einstellungen",
          setToastDatas,
        ),
      );
  }, [api, isCreditNotes]);

  useEffect(() => {
    const localController = new AbortController();
    setLoading(true);
    setSelectedInvoiceIds(new Set());
    lastSelectedIndex.current = null;

    const request = {
      limit: PAGE_SIZE,
      offset: pageIndex * PAGE_SIZE,
      o: ordering,
      member: params.get("member") ?? undefined,
      period: params.get("period") ?? undefined,
      month: params.get("month") ? Number(params.get("month")) : undefined,
      year: params.get("year") ? Number(params.get("year")) : undefined,
      status: params.get("status") ?? undefined,
    };
    const loadPage = isCreditNotes
      ? api.invoicesAdminCreditNotesApiListRetrieve(request, {
          signal: localController.signal,
        })
      : api.invoicesAdminApiListRetrieve(request, {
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
          "Fehler beim Laden der Rechnungen",
          setToastDatas,
        );
        setLoading(false);
      });

    return () => localController.abort();
  }, [api, params, pageIndex, ordering, reloadCount, isCreditNotes]);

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

  function toggleRow(invoiceId: string) {
    setSelectedInvoiceIds((previous) => {
      const next = new Set(previous);
      if (next.has(invoiceId)) {
        next.delete(invoiceId);
      } else {
        next.add(invoiceId);
      }
      return next;
    });
  }

  function toggleSelectAll(checked: boolean) {
    setSelectedInvoiceIds(
      checked
        ? new Set((listPage?.results ?? []).map((row) => row.invoiceId))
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
      setSelectedInvoiceIds((previous) => {
        const next = new Set(previous);
        for (let i = start; i <= end; i += 1) {
          next.add(rows[i].invoiceId);
        }
        return next;
      });
    } else if (event.ctrlKey || event.metaKey) {
      toggleRow(row.invoiceId);
    } else if (selectedInvoiceIds.has(row.invoiceId)) {
      setSelectedInvoiceIds(new Set());
    } else {
      setSelectedInvoiceIds(new Set([row.invoiceId]));
    }
    lastSelectedIndex.current = index;
  }

  function buildExportUrl(path: string) {
    const exportParams = new URLSearchParams(params);
    exportParams.delete("page");
    // The export views filter on their own, so the tab has to state its document type.
    exportParams.set(
      "document_type",
      isCreditNotes ? "credit_note" : "invoice",
    );
    return `/invoices/${path}?${exportParams.toString()}`;
  }

  function showSuccess(title: string) {
    addToast(
      { title: title, variant: "success", id: `${Date.now()}-${title}` },
      setToastDatas,
    );
  }

  async function readErrorMessage(error: unknown): Promise<string> {
    if (error instanceof ResponseError) {
      try {
        const body = await error.response.json();
        if (body?.code) {
          return INVOICE_ERROR_MESSAGES[body.code] ?? body.code;
        }
        if (body?.error) return body.error;
        if (body?.detail) return body.detail;
      } catch {
        // The body is not JSON (for example a plain HTML error page).
      }
    }
    return "Unbekannter Fehler";
  }

  async function runForSelected(
    action: (invoiceId: string) => Promise<unknown>,
  ): Promise<boolean> {
    for (const invoiceId of Array.from(selectedInvoiceIds)) {
      try {
        await action(invoiceId);
      } catch (error) {
        const message = await readErrorMessage(error);
        setActionError(message);
        addToast(
          {
            title: message,
            variant: "danger",
            id: `${Date.now()}-${invoiceId}`,
          },
          setToastDatas,
        );
        return false;
      }
      setActionError(undefined);
    }
    return true;
  }

  function sendSelected() {
    setActionLoading(true);
    runForSelected((invoiceId) =>
      api.invoicesSendCreate({ invoiceId: invoiceId }),
    )
      .then((success) => {
        if (success) {
          showSuccess("Die Rechnungen wurden versendet.");
          reloadList();
        }
      })
      .finally(() => setActionLoading(false));
  }

  function recreateSelected() {
    setActionLoading(true);
    runForSelected((invoiceId) =>
      api.invoicesRecreateCreate({ invoiceId: invoiceId }),
    )
      .then((success) => {
        if (success) {
          showSuccess("Die Rechnungen wurden neu erstellt.");
          reloadList();
        }
      })
      .finally(() => setActionLoading(false));
  }

  function runModalAction(action: InvoiceAction, createCreditNote: boolean) {
    setActionLoading(true);
    runForSelected((invoiceId) => {
      if (action === "delete") {
        return api.invoicesDestroy({ invoiceId: invoiceId });
      }
      if (action === "cancel") {
        return api.invoicesCancelCreate({
          invoiceId: invoiceId,
          invoiceCancelRequestRequest: {
            createCreditNote: createCreditNote,
          },
        });
      }
      return api.invoicesReissueCreate({
        invoiceId: invoiceId,
        invoiceCancelRequestRequest: {
          createCreditNote: createCreditNote,
        },
      });
    })
      .then((success) => {
        if (success) {
          setActionModalOpen(false);
          showSuccess(
            action === "delete"
              ? "Die Belege wurden gelöscht."
              : action === "cancel"
                ? "Die Belege wurden storniert."
                : "Die Belege wurden storniert und neu erzeugt.",
          );
          reloadList();
        }
      })
      .finally(() => setActionLoading(false));
  }

  const helpText = isCreditNotes
    ? INVOICE_LIST_HELP.credit_notes
    : INVOICE_LIST_HELP.invoices;
  const countLabel = isCreditNotes ? "Gutschriften" : "Rechnungen";
  const sumLabel = isCreditNotes ? "Gutschriftsbetrag" : "Rechnungsbetrag";
  const sum = isCreditNotes
    ? listPage?.creditNoteTotalSum
    : listPage?.invoiceTotalSum;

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
                <TapirHelpButton
                  text={helpText}
                  buttonSize={"sm"}
                  icon={"help_outline"}
                />
              </h4>
              <small className={"text-muted"}>
                {sumLabel}:{" "}
                {sum === undefined ? "" : formatCurrency(Number(sum))}
              </small>
            </span>
            <div
              className={"d-flex flex-wrap justify-content-end gap-3 ms-auto"}
            >
              <ButtonGroup>
                <TapirButton
                  variant={"outline-primary"}
                  icon={"send"}
                  onClick={sendSelected}
                  disabled={!canSend || actionLoading}
                  tooltip={"Versenden"}
                  tootlipPosition={"bottom"}
                />
                <TapirButton
                  variant={"outline-primary"}
                  icon={"refresh"}
                  onClick={recreateSelected}
                  disabled={
                    !canManage || selectedRows.length === 0 || actionLoading
                  }
                  tooltip={"Neu erstellen"}
                  tootlipPosition={"bottom"}
                />
                <TapirButton
                  variant={"outline-primary"}
                  icon={"cancel"}
                  onClick={() => {
                    setActionError(undefined);
                    setActionModalOpen(true);
                  }}
                  disabled={!canOpenActionModal || actionLoading}
                  tooltip={"Stornieren…"}
                  tootlipPosition={"bottom"}
                />
              </ButtonGroup>
              <ButtonGroup>
                <TapirButton
                  variant={"outline-success"}
                  icon={"folder_zip"}
                  href={buildExportUrl("admin/month.zip")}
                  tooltip={"Gefilterte Liste als ZIP herunterladen"}
                  tootlipPosition={"bottom"}
                />
                <TapirButton
                  variant={"outline-success"}
                  icon={"download"}
                  href={buildExportUrl("admin/export.csv")}
                  tooltip={"Gefilterte Liste als CSV exportieren"}
                  tootlipPosition={"bottom"}
                />
              </ButtonGroup>
            </div>
          </Card.Header>
          <Card.Body
            className={"p-0"}
            style={{ height: "calc(100vh - 14em)", overflow: "scroll" }}
          >
            <InvoiceAdminListTable
              rows={listPage?.results ?? []}
              loading={loading}
              nbPlaceholderRows={listPage?.results.length || PAGE_SIZE}
              preset={preset}
              ordering={ordering}
              setOrdering={(newOrdering) => updateFilters({ o: newOrdering })}
              selectedInvoiceIds={selectedInvoiceIds}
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
          <InvoiceAdminListFilterCard
            config={config}
            params={params}
            updateFilters={updateFilters}
          />
        )}
      </div>
      <InvoiceActionModal
        open={actionModalOpen}
        selectedCount={selectedRows.length}
        canDelete={canDelete}
        canCancel={canCancel}
        canReissue={canReissue}
        errorMessage={actionError}
        loading={actionLoading}
        onClose={() => setActionModalOpen(false)}
        onAction={runModalAction}
      />
      <TapirToastContainer
        toastDatas={toastDatas}
        setToastDatas={setToastDatas}
      />
    </>
  );
};

export default InvoiceAdminList;
