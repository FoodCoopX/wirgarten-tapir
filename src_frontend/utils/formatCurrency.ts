import { formatAmountNumber } from "./formatAmountNumber.ts";

export function formatCurrency(value: number): string {
  return formatAmountNumber(value) + "\u00A0€";
}
