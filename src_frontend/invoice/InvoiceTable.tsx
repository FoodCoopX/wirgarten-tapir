import dayjs from "dayjs";
import "dayjs/locale/de";
import React, { useEffect, useState } from "react";
import { Badge, Table } from "react-bootstrap";
import { Invoice, InvoiceStatusEnum, InvoicesApi } from "../api-client";
import TapirToastContainer from "../components/TapirToastContainer.tsx";
import { useApi } from "../hooks/useApi.ts";
import { ToastData } from "../types/ToastData.ts";
import { formatCurrency } from "../utils/formatCurrency.ts";
import { handleRequestError } from "../utils/handleRequestError.ts";

const invoiceStatusBadges: Record<
  InvoiceStatusEnum,
  { label: string; background: string }
> = {
  draft: { label: "Entwurf", background: "secondary" },
  created: { label: "Erstellt", background: "info" },
  sent: { label: "Versendet", background: "success" },
  cancelled: { label: "Storniert", background: "danger" },
};

const InvoiceStatusBadge: React.FC<{ status?: InvoiceStatusEnum }> = ({
  status,
}) => {
  if (!status) {
    return <>–</>;
  }
  const badge = invoiceStatusBadges[status];
  return <Badge bg={badge.background}>{badge.label}</Badge>;
};

const InvoiceTable: React.FC = () => {
  const api = useApi(InvoicesApi);
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [loading, setLoading] = useState(true);
  const [toastDatas, setToastDatas] = useState<ToastData[]>([]);

  dayjs.locale("de");

  useEffect(() => {
    loadInvoices();
  }, []);

  async function loadInvoices() {
    setLoading(true);
    try {
      setInvoices(await api.invoicesApiListList());
    } catch (error) {
      handleRequestError(
        error,
        "Fehler beim Laden der Rechnungen",
        setToastDatas,
      );
    } finally {
      setLoading(false);
    }
  }

  function totalGross(invoice: Invoice): number {
    // The generated client types decimal fields as string; formatCurrency wants a number.
    return (invoice.items ?? []).reduce(
      (sum, item) => sum + Number(item.amountGross ?? 0),
      0,
    );
  }

  function formatDate(value?: string): string {
    return value ? dayjs(value).format("DD.MM.YYYY") : "–";
  }

  return (
    <>
      <TapirToastContainer
        toastDatas={toastDatas}
        setToastDatas={setToastDatas}
      />

      {loading ? (
        <p>Lade Rechnungen …</p>
      ) : invoices.length === 0 ? (
        <p className="text-muted">Keine Rechnungen vorhanden.</p>
      ) : (
        <Table>
          <thead>
            <tr>
              <th>Rechnungsnummer</th>
              <th>Rechnungsdatum</th>
              <th>Leistungszeitraum</th>
              <th>Status</th>
              <th className="text-end">Betrag</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {invoices.map((invoice) => (
              <tr key={invoice.id}>
                <td>{invoice.number ?? "–"}</td>
                <td>{formatDate(invoice.invoiceDate)}</td>
                <td>
                  {formatDate(invoice.periodStart)} –{" "}
                  {formatDate(invoice.periodEnd)}
                </td>
                <td>
                  <InvoiceStatusBadge status={invoice.status} />
                </td>
                <td className="text-end">
                  {formatCurrency(totalGross(invoice))}
                </td>
                <td className="text-end text-nowrap">
                  <a
                    className="btn btn-link p-0"
                    href={`/invoices/${invoice.id}/preview`}
                    target="_blank"
                    rel="noreferrer"
                  >
                    Vorschau
                  </a>
                  <a
                    className="btn btn-link p-0 ms-2"
                    href={`/invoices/${invoice.id}/file`}
                  >
                    PDF
                  </a>
                </td>
              </tr>
            ))}
          </tbody>
        </Table>
      )}
    </>
  );
};

export default InvoiceTable;
