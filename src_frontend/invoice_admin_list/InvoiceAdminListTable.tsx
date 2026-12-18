import React from "react";
import { Badge, Form, Table } from "react-bootstrap";
import { InvoiceAdminListRow } from "../api-client";
import PlaceholderTableRows from "../components/PlaceholderTableRows.tsx";
import SortableTableHeader from "../components/SortableTableHeader.tsx";
import TapirHelpButton from "../components/TapirHelpButton.tsx";
import { formatCurrency } from "../utils/formatCurrency.ts";
import { formatDateNumeric } from "../utils/formatDateNumeric.ts";
import { CONTRACTS_COLUMN_HELP, STATUS_HELP } from "./helpTexts.ts";

const CENTERED: React.CSSProperties = { textAlign: "center" };
const RIGHT: React.CSSProperties = { textAlign: "right" };

/** A quantity has at most two decimals and no trailing zeros: "3", "1,5". */
function formatQuantity(quantity: number): string {
  return quantity.toLocaleString("de-DE", { maximumFractionDigits: 2 });
}

interface InvoiceAdminListTableProps {
  rows: InvoiceAdminListRow[];
  loading: boolean;
  nbPlaceholderRows: number;
  preset: string;
  ordering: string | undefined;
  setOrdering: (ordering: string) => void;
  selectedInvoiceIds: Set<string>;
  onToggleSelectAll: (checked: boolean) => void;
  onToggleRow: (invoiceId: string) => void;
  onRowClicked: (
    event: React.MouseEvent<HTMLTableRowElement>,
    index: number,
  ) => void;
}

const InvoiceAdminListTable: React.FC<InvoiceAdminListTableProps> = ({
  rows,
  loading,
  nbPlaceholderRows,
  preset,
  ordering,
  setOrdering,
  selectedInvoiceIds,
  onToggleSelectAll,
  onToggleRow,
  onRowClicked,
}) => {
  const isCreditNotes = preset === "credit_notes";
  const nbColumns = 10;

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

  function buildStatusBadge(row: InvoiceAdminListRow) {
    const background =
      row.status === "cancelled"
        ? "danger"
        : row.status === "sent"
          ? "success"
          : row.status === "created"
            ? "primary"
            : "secondary";
    return <Badge bg={background}>{row.statusLabel}</Badge>;
  }

  function buildPeriod(row: InvoiceAdminListRow) {
    // A coop share is a capital contribution, not a service: no service period.
    if (row.purpose === "coop_shares") return "–";
    return `${formatDateNumeric(row.periodStart)} - ${formatDateNumeric(
      row.periodEnd,
    )}`;
  }

  function buildAmount(row: InvoiceAdminListRow) {
    if (isCreditNotes) {
      return row.creditNoteAmount === null
        ? "–"
        : formatCurrency(Number(row.creditNoteAmount));
    }
    return row.invoiceAmount === null
      ? "–"
      : formatCurrency(Number(row.invoiceAmount));
  }

  const allSelected =
    rows.length > 0 &&
    rows.every((row) => selectedInvoiceIds.has(row.invoiceId));
  const someSelected =
    rows.some((row) => selectedInvoiceIds.has(row.invoiceId)) && !allSelected;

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
          {buildSortableHeader("number", "#")}
          {buildSortableHeader("member__last_name", "Mitglied")}
          {buildSortableHeader("invoice_date", "Rechnungsdatum", CENTERED)}
          {buildSortableHeader("sent_at", "Versendet am", CENTERED)}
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
          {buildSortableHeader("period_start", "Leistungszeitraum", CENTERED)}
          {buildSortableHeader("item_count", "Positionen", CENTERED)}
          {buildSortableHeader(
            isCreditNotes ? "credit_note_total" : "invoice_total",
            isCreditNotes ? "Gutschriftsbetrag" : "Rechnungsbetrag",
            RIGHT,
          )}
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
              key={row.invoiceId}
              className={
                selectedInvoiceIds.has(row.invoiceId)
                  ? "table-active"
                  : undefined
              }
              style={{ cursor: "pointer" }}
              onClick={(event) => onRowClicked(event, index)}
            >
              <td onClick={(event) => event.stopPropagation()}>
                <Form.Check
                  type={"checkbox"}
                  aria-label={"Beleg auswählen"}
                  checked={selectedInvoiceIds.has(row.invoiceId)}
                  onChange={() => onToggleRow(row.invoiceId)}
                />
              </td>
              <td>
                <a href={row.documentUrl} target={"_blank"} rel={"noreferrer"}>
                  {row.number ?? "–"}
                </a>
              </td>
              <td>
                <a href={row.memberUrl}>{row.memberDisplayName}</a>
              </td>
              <td style={CENTERED}>{formatDateNumeric(row.invoiceDate)}</td>
              <td style={CENTERED}>
                {row.sentAt ? formatDateNumeric(row.sentAt) : "nicht versendet"}
              </td>
              <td style={CENTERED}>{buildStatusBadge(row)}</td>
              <td style={CENTERED}>{buildPeriod(row)}</td>
              <td>
                {row.items.map((item, itemIndex) => (
                  <div key={itemIndex}>
                    {formatQuantity(Number(item.quantity))} ×{" "}
                    {formatCurrency(Number(item.unitPriceGross))}{" "}
                    <a
                      href={item.paymentsUrl}
                      target={"_blank"}
                      rel={"noreferrer"}
                    >
                      {item.description}
                    </a>
                  </div>
                ))}
              </td>
              <td style={RIGHT}>{buildAmount(row)}</td>
              <td>
                {row.contractLinks.length === 0
                  ? "–"
                  : row.contractLinks.map((link) => (
                      <div key={link.url}>
                        <a href={link.url} target={"_blank"} rel={"noreferrer"}>
                          {link.label ?? "Verträge"}
                        </a>
                      </div>
                    ))}
              </td>
            </tr>
          ))}
      </tbody>
    </Table>
  );
};

export default InvoiceAdminListTable;
