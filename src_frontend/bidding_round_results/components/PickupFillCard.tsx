import type { ChartData, ChartOptions } from "chart.js";
import React, { useMemo } from "react";
import { Bar } from "react-chartjs-2";

import { Fraction, MathText } from "../../components/Formula.tsx";
import { formatNumber, formatPercent } from "../../utils/resultsFormat.ts";
import type { BiddingRoundPickupFillRow } from "../types.ts";
import "../utils/chartSetup.ts";
import CollapsibleCard from "./CollapsibleCard.tsx";

interface PickupFillCardProps {
  open: boolean;
  onToggle: () => void;
  pickupFill: BiddingRoundPickupFillRow[];
}

const FILL_COLORS = {
  normal: "rgba(13, 110, 253, 0.6)",
  almostFull: "rgba(255, 193, 7, 0.85)",
  full: "rgba(220, 53, 69, 0.7)",
  unknown: "rgba(108, 117, 125, 0.25)",
};

function fillColor(fill: number | null): string {
  if (fill === null) {
    return FILL_COLORS.unknown;
  }
  if (fill >= 100) {
    return FILL_COLORS.full;
  }
  if (fill >= 90) {
    return FILL_COLORS.almostFull;
  }
  return FILL_COLORS.normal;
}

function fillLabel(entry: BiddingRoundPickupFillRow): string {
  if (entry.fillPercent === null) {
    return "keine Kapazität gepflegt";
  }
  return `${formatPercent(entry.fillPercent)} · ${formatNumber(
    entry.demand,
  )} / ${formatNumber(entry.capacity)} Anteile`;
}

const PickupFillCard: React.FC<PickupFillCardProps> = ({
  open,
  onToggle,
  pickupFill,
}) => {
  const pickupChartData: ChartData<"bar"> = useMemo(
    () => ({
      labels: pickupFill.map((entry) => entry.pickupLocationName),
      datasets: [
        {
          label: "Füllstandsquote",
          data: pickupFill.map((entry) => entry.fillPercent),
          backgroundColor: pickupFill.map((entry) =>
            fillColor(entry.fillPercent),
          ),
          borderWidth: 1,
        },
      ],
    }),
    [pickupFill],
  );

  const pickupChartOptions: ChartOptions<"bar"> = useMemo(
    () => ({
      indexAxis: "y",
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (context) => {
              const entry = pickupFill[context.dataIndex];
              if (entry.fillPercent === null) {
                return "Keine Kapazität gepflegt";
              }
              return `Füllstand ${formatPercent(
                entry.fillPercent,
              )} · Nachfrage ${formatNumber(
                entry.demand,
              )} / Kapazität ${formatNumber(entry.capacity)} Anteile`;
            },
          },
        },
      },
      scales: {
        x: {
          beginAtZero: true,
          suggestedMax: 100,
          ticks: {
            callback: (value) => `${value} %`,
          },
          title: { display: true, text: "Füllstand" },
        },
        y: {
          grid: { display: false },
          ticks: {
            callback: (_value, index) => [
              pickupFill[index].pickupLocationName,
              fillLabel(pickupFill[index]),
            ],
          },
        },
      },
    }),
    [pickupFill],
  );

  return (
    <CollapsibleCard
      title={"Abholort-Füllstand"}
      open={open}
      onToggle={onToggle}
    >
      <div className="text-muted small mb-2 d-flex flex-wrap align-items-center gap-3">
        <span className="d-inline-flex align-items-center gap-1">
          {"Füllstandsquote ="}
          <Fraction
            label={"Füllstandsquote gleich Nachfrage geteilt durch Kapazität"}
            numerator={<MathText>Nachfrage</MathText>}
            denominator={<MathText>Kapazität</MathText>}
          />
        </span>
        <span className="d-inline-flex align-items-center gap-1">
          <span
            className="d-inline-block rounded"
            style={{
              width: "0.75rem",
              height: "0.75rem",
              backgroundColor: FILL_COLORS.normal,
            }}
          />
          {"< 90 %"}
        </span>
        <span className="d-inline-flex align-items-center gap-1">
          <span
            className="d-inline-block rounded"
            style={{
              width: "0.75rem",
              height: "0.75rem",
              backgroundColor: FILL_COLORS.almostFull,
            }}
          />
          {"≥ 90 %"}
        </span>
        <span className="d-inline-flex align-items-center gap-1">
          <span
            className="d-inline-block rounded"
            style={{
              width: "0.75rem",
              height: "0.75rem",
              backgroundColor: FILL_COLORS.full,
            }}
          />
          {"≥ 100 % (voll/überfüllt)"}
        </span>
      </div>
      <div style={{ height: `${Math.max(200, pickupFill.length * 48)}px` }}>
        <Bar data={pickupChartData} options={pickupChartOptions} />
      </div>
      <ul className="visually-hidden">
        {pickupFill.map((entry) => (
          <li key={entry.pickupLocationId}>
            {`${entry.pickupLocationName}: ${
              entry.fillPercent === null
                ? "keine Kapazität gepflegt"
                : `${formatPercent(entry.fillPercent)}, ${formatNumber(
                    entry.demand,
                  )} von ${formatNumber(entry.capacity)} Anteilen`
            }`}
          </li>
        ))}
      </ul>
    </CollapsibleCard>
  );
};

export default PickupFillCard;
