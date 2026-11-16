export function formatPercent(value: number | null | undefined): string {
  if (value === null || value === undefined) {
    return "–";
  }
  return `${value.toLocaleString("de-DE", {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  })} %`;
}
