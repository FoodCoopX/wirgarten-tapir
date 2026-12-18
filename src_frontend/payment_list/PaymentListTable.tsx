import React from "react";
import { Badge, Form, Table } from "react-bootstrap";
import { PaymentListRow } from "../api-client";
import PlaceholderTableRows from "../components/PlaceholderTableRows.tsx";
import SortableTableHeader from "../components/SortableTableHeader.tsx";
import TapirHelpButton from "../components/TapirHelpButton.tsx";
import { formatCurrency } from "../utils/formatCurrency.ts";
import { formatDateNumeric } from "../utils/formatDateNumeric.ts";
import { CONTRACTS_COLUMN_HELP, STATUS_HELP } from "./helpTexts.ts";

const CENTERED: React.CSSProperties = { textAlign: "center" };
const RIGHT: React.CSSProperties = { textAlign: "right" };

interface PaymentListTableProps {
  rows: PaymentListRow[];
  loading: boolean;
  nbPlaceholderRows: number;
  kind: string;
  invoicesEnabled: boolean;
  ordering: string | undefined;
  setOrdering: (ordering: string) => void;
  selectedPaymentIds: Set<string>;
  onToggleSelectAll: (checked: boolean) => void;
  onToggleRow: (paymentId: string) => void;
  onRowClicked: (
    event: React.MouseEvent<HTMLTableRowElement>,
    index: number,
  ) => void;
}

const PaymentListTable: React.FC<PaymentListTableProps> = ({
  rows,
  loading,
  nbPlaceholderRows,
  kind,
  invoicesEnabled,
  ordering,
  setOrdering,
  selectedPaymentIds,
  onToggleSelectAll,
  onToggleRow,
  onRowClicked,
}) => {
  const isPayouts = kind === "payouts";
  const showInvoiceNumber = invoicesEnabled && !isPayouts;
  const showCreditNoteNumber = invoicesEnabled;
  const showInvoiceAmount = invoicesEnabled && !isPayouts;
  const nbColumns =
    1 +
    (showInvoiceNumber ? 1 : 0) +
    (showCreditNoteNumber ? 1 : 0) +
    6 +
    (showInvoiceAmount ? 1 : 0) +
    (isPayouts ? 1 : 0) +
    3;

  function buildSortableHeader(
    field: string,
    label: React.ReactNode,
    style?: React.CSSProperties,
  ) {
    return (
      <SortableTableHeader
        field={field}
        ordering={ordering}
        setOrdering={setOrdering}
        style={style}
      >
        {label}
      </SortableTableHeader>
    );
  }

  function buildStatusBadge(row: PaymentListRow) {
    const background =
      row.status === "PAID"
        ? "success"
        : row.status === "EXPORTED"
          ? "primary"
          : "secondary";
    return <Badge bg={background}>{row.statusLabel}</Badge>;
  }

  function buildContractLinks(row: PaymentListRow) {
    if (row.contractLinks.length === 0) {
      return "–";
    }
    return row.contractLinks.map((link) => (
      <div key={link.url}>
        <a href={link.url} target="_blank" rel="noreferrer">
          {link.label ?? "Verträge"}
        </a>
      </div>
    ));
  }

  const allSelected =
    rows.length > 0 &&
    rows.every((row) => selectedPaymentIds.has(row.paymentId));
  const someSelected =
    rows.some((row) => selectedPaymentIds.has(row.paymentId)) && !allSelected;

  return (
    <Table striped hover className={"mb-0 align-middle text-nowrap"}>
      <thead className={"sticky-top"} style={{ zIndex: 2 }}>
        <tr>
          <th style={{ width: "2em" }}>
            <Form.Check
              type={"checkbox"}
              aria-label={"Alle auswählen"}
              checked={allSelected}
              ref={(element) => {
                if (element) element.indeterminate = someSelected;
              }}
              onChange={(event) => onToggleSelectAll(event.target.checked)}
            />
          </th>
          {showInvoiceNumber &&
            buildSortableHeader("invoice_number", "Rechnungsnr.")}
          {showCreditNoteNumber &&
            buildSortableHeader("credit_note_number", "Gutschriftsnr.")}
          {buildSortableHeader("mandate_ref__member__last_name", "Mitglied")}
          {buildSortableHeader("due_date", "Fällig am", CENTERED)}
          {buildSortableHeader("transaction__month", "Export", CENTERED)}
          {buildSortableHeader(
            "subscription_payment_range_start",
            "Zeitraum",
            CENTERED,
          )}
          {buildSortableHeader("type", "Zahlungstyp", CENTERED)}
          {buildSortableHeader("credit_purpose", "Verwendungszweck")}
          {showInvoiceAmount &&
            buildSortableHeader("invoice_total", "Zahlungsbetrag", RIGHT)}
          {isPayouts &&
            buildSortableHeader("credit_total", "Auszahlungsbetrag", RIGHT)}
          {buildSortableHeader(
            "status",
            <span
              className={"d-inline-flex align-items-center gap-1"}
              onClick={(event) => event.stopPropagation()}
            >
              Status{" "}
              <TapirHelpButton
                text={STATUS_HELP}
                buttonSize={"sm"}
                icon={"help_outline"}
              />
            </span>,
            CENTERED,
          )}
          {buildSortableHeader("mandate_ref__ref", "Mandatsreferenz")}
          <th>
            <span className={"d-inline-flex align-items-center gap-1"}>
              Verträge
              <TapirHelpButton
                text={CONTRACTS_COLUMN_HELP}
                buttonSize={"sm"}
                icon={"help_outline"}
              />
            </span>
          </th>
        </tr>
      </thead>
      <tbody>
        {loading && (
          <PlaceholderTableRows
            nbRows={nbPlaceholderRows}
            nbColumns={nbColumns}
            size={"sm"}
          />
        )}
        {!loading &&
          rows.map((row, index) => (
            <tr
              key={row.paymentId}
              className={
                selectedPaymentIds.has(row.paymentId)
                  ? "table-active"
                  : undefined
              }
              style={{ cursor: "pointer" }}
              onClick={(event) => onRowClicked(event, index)}
            >
              <td onClick={(event) => event.stopPropagation()}>
                <Form.Check
                  type={"checkbox"}
                  aria-label={"Zahlung auswählen"}
                  checked={selectedPaymentIds.has(row.paymentId)}
                  onChange={() => onToggleRow(row.paymentId)}
                />
              </td>
              {showInvoiceNumber && (
                <td>
                  {row.invoices.length === 0
                    ? "–"
                    : row.invoices.map((invoice, invoiceIndex) => (
                        <React.Fragment key={invoice.id}>
                          {invoiceIndex > 0 && ", "}
                          <a
                            href={invoice.url}
                            target="_blank"
                            rel="noreferrer"
                          >
                            {invoice.number ?? "–"}
                          </a>
                        </React.Fragment>
                      ))}
                </td>
              )}
              {showCreditNoteNumber && (
                <td>
                  {row.creditNotes.length === 0
                    ? "–"
                    : row.creditNotes.map((creditNote) => (
                        <div key={creditNote.id}>
                          <a
                            href={creditNote.url}
                            target="_blank"
                            rel="noreferrer"
                          >
                            {creditNote.number ?? "–"}
                          </a>
                        </div>
                      ))}
                </td>
              )}
              <td>
                <a href={row.memberUrl}>{row.memberDisplayName}</a>
              </td>
              <td style={CENTERED}>{formatDateNumeric(row.dueDate)}</td>
              <td style={CENTERED}>{row.exportMonth ?? "–"}</td>
              <td style={CENTERED}>
                {row.rangeStart
                  ? `${formatDateNumeric(row.rangeStart)} – ${formatDateNumeric(row.rangeEnd)}`
                  : "–"}
              </td>
              <td style={CENTERED}>{row.typeLabel}</td>
              <td title={row.comment || undefined}>{row.purpose || "–"}</td>
              {showInvoiceAmount && (
                <td style={RIGHT}>
                  {formatCurrency(Number(row.invoiceTotal))}
                </td>
              )}
              {isPayouts && (
                <td style={RIGHT}>{formatCurrency(Number(row.creditTotal))}</td>
              )}
              <td style={CENTERED}>{buildStatusBadge(row)}</td>
              <td>{row.mandateReference}</td>
              <td>{buildContractLinks(row)}</td>
            </tr>
          ))}
      </tbody>
    </Table>
  );
};

export default PaymentListTable;
