import React from "react";
import { Form, Table } from "react-bootstrap";

import { ProductTypeOption } from "../../api-client/models/ProductTypeOption.ts";
import TapirHelpButton from "../../components/TapirHelpButton.tsx";
import { formatCurrency } from "../../utils/formatCurrency.ts";
import { PriceDraft, RoundFormState } from "../types.ts";

function referencePrice(price: PriceDraft): string {
  const reference = Number(price.referenceValue);
  const size = Number(price.size);
  if (
    !price.referenceValue ||
    !price.size ||
    !Number.isFinite(reference) ||
    !Number.isFinite(size)
  ) {
    return "–";
  }
  return formatCurrency(reference * size);
}

const REFERENCE_VALUE_TABLE_HELP_TEXT = (
  <p className={"mb-0"}>
    Der <strong>Richtwert</strong> ist der Preis der Anteilsgröße aus der
    gewählten Vertragsperiode. Er wird aus der Produktkonfiguration übernommen,
    ist hier nicht änderbar und wird beim Sperren des Durchschnittsgebots
    festgeschrieben.
  </p>
);

const MINIMUM_AMOUNT_TABLE_HELP_TEXT = (
  <p className={"mb-0"}>
    Der <strong>Mindestbetrag</strong> ist die frei setzbare Untergrenze für ein
    Gebot je Anteil dieser Anteilsgröße und Monat. Er darf den Richtwert der
    Anteilsgröße nicht übersteigen. Die <strong>Anteilsgröße</strong> wird aus
    der Produktkonfiguration der Vertragsperiode übernommen; fehlt sie dort,
    lässt sich die Beitragsrunde nicht speichern.
  </p>
);

interface RoundPricesTableProps {
  productType: ProductTypeOption;
  form: RoundFormState;
  onPriceChange: (
    productId: string,
    field: keyof PriceDraft,
    value: string,
  ) => void;
}

const RoundPricesTable: React.FC<RoundPricesTableProps> = ({
  productType,
  form,
  onPriceChange,
}) => {
  return (
    <>
      <h5 className={"mt-4"}>Werte je Anteilsgröße</h5>
      <Table size={"sm"} bordered>
        <thead>
          <tr>
            <th>Produkt</th>
            <th>
              <span className={"d-inline-flex align-items-center gap-1"}>
                Richtwert (€/Monat)
                <TapirHelpButton
                  buttonSize={"sm"}
                  title={"Richtwert"}
                  text={REFERENCE_VALUE_TABLE_HELP_TEXT}
                />
              </span>
            </th>
            <th>
              <span className={"d-inline-flex align-items-center gap-1"}>
                Mindestbetrag (€/Monat)
                <TapirHelpButton
                  buttonSize={"sm"}
                  title={"Mindestbetrag"}
                  text={MINIMUM_AMOUNT_TABLE_HELP_TEXT}
                />
              </span>
            </th>
          </tr>
        </thead>
        <tbody>
          {productType.products
            .filter((product) => form.prices[product.id] !== undefined)
            .map((product) => (
              <tr key={product.id}>
                <td>{product.name}</td>
                <td>{referencePrice(form.prices[product.id])}</td>
                <td>
                  <Form.Control
                    size={"sm"}
                    value={form.prices[product.id].minAmount}
                    onChange={(event) =>
                      onPriceChange(product.id, "minAmount", event.target.value)
                    }
                  />
                </td>
              </tr>
            ))}
        </tbody>
      </Table>
    </>
  );
};

export default RoundPricesTable;
