import React from "react";
import { Form, Table } from "react-bootstrap";

import { ProductTypeOption } from "../../api-client/models/ProductTypeOption.ts";
import { PriceDraft, RoundFormState } from "../types.ts";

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
            <th>Richtwert (€/Monat)</th>
            <th>Mindestbetrag (€/Monat)</th>
            <th>Produktgröße</th>
          </tr>
        </thead>
        <tbody>
          {productType.products
            .filter((product) => form.prices[product.id] !== undefined)
            .map((product) => (
              <tr key={product.id}>
                <td>{product.name}</td>
                <td>
                  <Form.Control
                    size={"sm"}
                    plaintext
                    readOnly
                    value={form.prices[product.id].referenceValue || "–"}
                  />
                </td>
                <td>
                  <Form.Control
                    size={"sm"}
                    value={form.prices[product.id].minAmount}
                    onChange={(event) =>
                      onPriceChange(product.id, "minAmount", event.target.value)
                    }
                  />
                </td>
                <td>
                  <Form.Control
                    size={"sm"}
                    value={form.prices[product.id].size}
                    onChange={(event) =>
                      onPriceChange(product.id, "size", event.target.value)
                    }
                  />
                </td>
              </tr>
            ))}
        </tbody>
      </Table>
      <Form.Text className={"d-block mt-2"}>
        Der <strong>Richtwert</strong> wird aus dem Feld „Preis (monatlich, €)“
        der Anteilsgröße in der gewählten Vertragsperiode übernommen und auf den
        Basisanteil umgerechnet (Produktpreis ÷ Produktgröße). Er gilt je Anteil
        und Monat, ist hier nicht änderbar und wird beim Sperren des
        Durchschnittsgebots festgeschrieben.
      </Form.Text>
      <Form.Text className={"d-block"}>
        Die <strong>Produktgröße</strong> ist der Faktor zur Basis-Anteilsgröße.
        Der Monatspreis dieser Anteilsgröße ergibt sich aus Gebot bzw.
        Durchschnittsgebot je Anteil × Produktgröße. Der Standardwert wird aus
        der Produktkonfiguration der gewählten Vertragsperiode übernommen und
        kann hier angepasst werden.
      </Form.Text>
    </>
  );
};

export default RoundPricesTable;
