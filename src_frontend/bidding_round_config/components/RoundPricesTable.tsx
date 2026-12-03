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
            <th>Produktgröße *</th>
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
                    value={form.prices[product.id].referenceValue}
                    onChange={(event) =>
                      onPriceChange(
                        product.id,
                        "referenceValue",
                        event.target.value,
                      )
                    }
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
    </>
  );
};

export default RoundPricesTable;
