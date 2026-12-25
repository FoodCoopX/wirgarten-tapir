import dayjs from "dayjs";
import React, { useEffect, useRef, useState } from "react";
import {
  CheckCircleFill,
  ExclamationTriangleFill,
  InfoCircleFill,
  Lightning,
  XCircleFill,
} from "react-bootstrap-icons";
import { BakeryApi, ResponseError } from "../../../api-client";
import type {
  SolverPreviewDetailResponse,
  SolverPreviewResponse,
  SolverPreviewSolutionSummary,
} from "../../../api-client/models";
import TapirButton from "../../../components/TapirButton";
import { useApi } from "../../../hooks/useApi";
import { deliveryDate } from "../../utils/weekdays";
import { BakerySpinner } from "../BakerySpinner";

interface SolverDiagnostic {
  level: "info" | "warning" | "error";
  category: string;
  breadName?: string | null;
  locationName?: string | null;
  message: string;
}

interface RunSolverCardProps {
  year: number;
  deliveryWeek: number;
  deliveryDay: number;
  // How long a run takes at most, for the progress bar; none without it.
  timeLimitSeconds?: number;
  hasSavedPlan?: boolean;
  onPreviewDetail?: (
    detail: SolverPreviewDetailResponse,
    previewId: string,
  ) => void;
  // The page goes back to the saved plan.
  onPreviewClosed?: () => void;
  onApplied?: () => void;
}

const DiagnosticIcon: React.FC<{ level: string }> = ({ level }) => {
  switch (level) {
    case "error":
      return <XCircleFill className="text-danger me-1" />;
    case "warning":
      return <ExclamationTriangleFill className="text-warning me-1" />;
    default:
      return <InfoCircleFill className="text-info me-1" />;
  }
};

const formatSeconds = (seconds: number) =>
  `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;

// The solver gives no progress of its own: the bar shows the time against
// its time limit, so a long run doesn't look stuck.
const SolverProgress: React.FC<{ timeLimitSeconds: number }> = ({
  timeLimitSeconds,
}) => {
  const [elapsedSeconds, setElapsedSeconds] = useState(0);

  useEffect(() => {
    const startedAt = Date.now();
    const timer = window.setInterval(
      () => setElapsedSeconds(Math.floor((Date.now() - startedAt) / 1000)),
      500,
    );
    return () => window.clearInterval(timer);
  }, []);

  const remainingSeconds = Math.max(timeLimitSeconds - elapsedSeconds, 0);
  const percent = Math.min((elapsedSeconds / timeLimitSeconds) * 100, 100);

  return (
    <div className="mt-2">
      <div
        className="progress"
        style={{ height: "6px" }}
        role="progressbar"
        aria-label="Fortschritt der Berechnung"
        aria-valuenow={Math.round(percent)}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div
          className="progress-bar bg-light"
          style={{ width: `${percent}%` }}
        />
      </div>
      <small className="text-white-50">
        {remainingSeconds > 0
          ? `Höchstens noch etwa ${formatSeconds(remainingSeconds)} (Zeitlimit ${formatSeconds(timeLimitSeconds)})`
          : "Zeitlimit erreicht, die Lösungen werden gleich angezeigt …"}
      </small>
    </div>
  );
};

const DiagnosticsList: React.FC<{ diagnostics: SolverDiagnostic[] }> = ({
  diagnostics,
}) => {
  if (!diagnostics || diagnostics.length === 0) return null;

  const errors = diagnostics.filter((d) => d.level === "error");
  const warnings = diagnostics.filter((d) => d.level === "warning");
  const infos = diagnostics.filter((d) => d.level === "info");
  const sorted = [...errors, ...warnings, ...infos];

  return (
    <div className="mt-2">
      <small className="text-white-50 d-block mb-1">Hinweise vom Solver:</small>
      <div
        className="list-group list-group-flush"
        style={{ fontSize: "0.8rem" }}
      >
        {sorted.map((d, i) => (
          <div
            key={i}
            className={`list-group-item py-1 px-2 border-0 ${
              d.level === "error"
                ? "bg-danger bg-opacity-10 text-danger"
                : d.level === "warning"
                  ? "bg-warning bg-opacity-10 text-dark"
                  : "bg-info bg-opacity-10 text-dark"
            }`}
            style={{ borderRadius: "4px", marginBottom: "2px" }}
          >
            <DiagnosticIcon level={d.level} />
            <span style={{ whiteSpace: "pre-line" }}>{d.message}</span>
          </div>
        ))}
      </div>
    </div>
  );
};

const hasSameQuantities = (
  a: SolverPreviewSolutionSummary,
  b: SolverPreviewSolutionSummary,
): boolean => {
  const totals = (solution: SolverPreviewSolutionSummary) =>
    JSON.stringify(
      solution.quantities.map((q) => `${q.breadId}: ${q.total}`).sort(),
    );
  return totals(a) === totals(b);
};

const describeSolution = (
  solutions: SolverPreviewSolutionSummary[],
  index: number,
): string => {
  const solution = solutions[index];
  const parts = [
    `${solution.totalBaked} Brote`,
    `${solution.sessionsUsed} ${solution.sessionsUsed === 1 ? "Ofengang" : "Ofengänge"}`,
  ];
  if (solution.membersWithPreferences > 0) {
    parts.push(
      `${solution.membersSatisfied} von ${solution.membersWithPreferences} Lieblingsbrot-Wünschen erfüllt`,
    );
  }
  parts.push(
    `${solution.deviation} Brote abseits der gleichmäßigen Verteilung`,
  );
  if (index > 0) {
    parts.push(
      hasSameQuantities(solution, solutions[0])
        ? "gleiche Brotmengen wie Lösung 1, aber anders verteilt oder gebacken"
        : "andere Brotmengen als Lösung 1",
    );
  }
  return parts.join(", ");
};

export const RunSolverCard: React.FC<RunSolverCardProps> = ({
  year,
  deliveryWeek,
  deliveryDay,
  timeLimitSeconds,
  hasSavedPlan = false,
  onPreviewDetail,
  onPreviewClosed,
  onApplied,
}) => {
  const bakeryApi = useApi(BakeryApi);

  const [running, setRunning] = useState(false);
  const [applying, setApplying] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [diagnostics, setDiagnostics] = useState<SolverDiagnostic[]>([]);

  const [previewResponse, setPreviewResponse] =
    useState<SolverPreviewResponse | null>(null);
  const [loadingIndex, setLoadingIndex] = useState<number | null>(null);
  const [detail, setDetail] = useState<SolverPreviewDetailResponse | null>(
    null,
  );

  // With its run: another run has a solution of the same number.
  const [applied, setApplied] = useState<{
    previewId: string;
    index: number;
  } | null>(null);
  const isApplied = (previewId: string | undefined, index: number | null) =>
    applied !== null &&
    applied.previewId === previewId &&
    applied.index === index;

  const isDayOver = deliveryDate(year, deliveryWeek, deliveryDay).isBefore(
    dayjs().startOf("day"),
  );

  // The plan on screen, which is the one that gets applied.
  const selectedIndex = detail?.solutionIndex ?? null;
  const isSelectedApplied =
    selectedIndex !== null &&
    isApplied(previewResponse?.previewId, selectedIndex);

  // The card is mounted anew for another week, while a run started before may
  // still be going: its result must not reach the page.
  const isMountedRef = useRef(true);
  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
    };
  }, []);

  // The API reports solver failures as 400 or 503 with {error, diagnostics}.
  const showSolverError = (error: unknown, fallback: string) => {
    if (!(error instanceof ResponseError)) {
      setError(error instanceof Error ? error.message : fallback);
      setDiagnostics([]);
      return;
    }
    error.response
      .json()
      .then((body: { error?: string; diagnostics?: SolverDiagnostic[] }) => {
        setError(body?.error || fallback);
        setDiagnostics(body?.diagnostics ?? []);
      })
      .catch(() => {
        setError(fallback);
        setDiagnostics([]);
      });
  };

  const closePreview = () => {
    setError(null);
    setDiagnostics([]);
    setPreviewResponse(null);
    setDetail(null);
    setApplied(null);
    onPreviewClosed?.();
  };

  // The server refuses a preview that was replaced, has expired or no longer
  // fits the orders: it can't be used any more.
  const handlePreviewError = (error: unknown, fallback: string) => {
    if (!isMountedRef.current) return;
    if (error instanceof ResponseError && error.response.status < 500) {
      closePreview();
    }
    showSolverError(error, fallback);
  };

  const handleRunPreview = () => {
    closePreview();
    setRunning(true);

    bakeryApi
      .bakeryApiBakerySolverPreviewCreate({
        solverPreviewRequestRequest: {
          year,
          deliveryWeek,
          deliveryDay,
          maxSolutions: 10,
        },
      })
      .then((response) => {
        if (!isMountedRef.current) return;
        setPreviewResponse(response);
        setDiagnostics(response.diagnostics ?? []);

        if (response.totalSolutions > 0) {
          loadDetail(response.previewId, 0);
        }
      })
      .catch((error) => showSolverError(error, "Solver fehlgeschlagen"))
      .finally(() => {
        setRunning(false);
      });
  };

  const loadDetail = (previewId: string, index: number) => {
    setLoadingIndex(index);
    setError(null);
    bakeryApi
      .bakeryApiBakerySolverPreviewDetailRetrieve({
        year,
        deliveryWeek,
        deliveryDay,
        previewId,
        solutionIndex: index,
      })
      .then((detailResponse) => {
        if (!isMountedRef.current) return;
        setDetail(detailResponse);
        if (isApplied(previewId, index)) {
          onPreviewClosed?.();
        } else {
          onPreviewDetail?.(detailResponse, previewId);
        }
      })
      .catch((error) =>
        handlePreviewError(error, `Fehler beim Laden von Lösung ${index + 1}`),
      )
      .finally(() => {
        setLoadingIndex(null);
      });
  };

  const handleApply = () => {
    if (selectedIndex === null || !previewResponse) return;
    setApplying(true);
    setError(null);
    bakeryApi
      .bakeryApiBakerySolverApplyCreate({
        solverApplyRequestRequest: {
          year,
          deliveryWeek,
          deliveryDay,
          previewId: previewResponse.previewId,
          solutionIndex: selectedIndex,
        },
      })
      .then(() => {
        if (!isMountedRef.current) return;
        setApplied({
          previewId: previewResponse.previewId,
          index: selectedIndex,
        });
        onApplied?.();
      })
      .catch((error) => handlePreviewError(error, "Anwenden fehlgeschlagen"))
      .finally(() => {
        setApplying(false);
      });
  };

  return (
    <div className="mt-2">
      <button
        className="btn btn-sm btn-light w-100"
        onClick={handleRunPreview}
        disabled={running || applying || loadingIndex !== null || isDayOver}
      >
        {running ? (
          <BakerySpinner className="spinner-border-sm me-1" />
        ) : (
          <Lightning className="me-1" />
        )}
        {running
          ? "Berechne Lösungen..."
          : hasSavedPlan
            ? "Backplan erneut berechnen"
            : "Backplan berechnen (Vorschau)"}
      </button>

      {isDayOver && (
        <small className="text-white d-block mt-1">
          Der Liefertag ist vorbei, der Backplan kann nicht mehr geändert
          werden.
        </small>
      )}

      {running && timeLimitSeconds !== undefined && (
        <SolverProgress timeLimitSeconds={timeLimitSeconds} />
      )}

      {previewResponse && previewResponse.totalSolutions > 0 && (
        <div className="mt-2">
          <div className="d-flex align-items-center gap-1 flex-wrap">
            <small className="text-white me-1">
              {previewResponse.totalSolutions} Lösung
              {previewResponse.totalSolutions > 1 ? "en" : ""}:
            </small>
            {previewResponse.solutions.map((_, i) => (
              <button
                key={i}
                className={`btn btn-sm ${i === selectedIndex ? "btn-light" : "btn-outline-light"}`}
                style={{
                  minWidth: "32px",
                  padding: "2px 6px",
                  fontSize: "0.75rem",
                }}
                onClick={() => loadDetail(previewResponse.previewId, i)}
                disabled={running || applying || loadingIndex !== null}
                title={`Lösung ${i + 1}: ${describeSolution(previewResponse.solutions, i)}`}
              >
                {i + 1}
              </button>
            ))}
          </div>

          {selectedIndex !== null && (
            <small className="text-white d-block mt-1">
              <strong>
                Lösung {selectedIndex + 1}
                {selectedIndex === 0 && " (empfohlen)"}:
              </strong>{" "}
              {describeSolution(previewResponse.solutions, selectedIndex)}
            </small>
          )}

          {isSelectedApplied ? (
            <div
              className="alert alert-success py-1 px-2 mt-2 mb-0"
              style={{ fontSize: "0.8rem" }}
              role="status"
            >
              <CheckCircleFill className="me-1" />
              Lösung {selectedIndex + 1} ist als Backplan gespeichert.
            </div>
          ) : (
            <>
              <button
                className="btn btn-sm btn-success w-100 mt-2"
                onClick={handleApply}
                disabled={applying || loadingIndex !== null || !detail}
              >
                {applying ? (
                  <BakerySpinner className="spinner-border-sm me-1" />
                ) : (
                  <CheckCircleFill className="me-1" />
                )}
                {selectedIndex === null
                  ? "Lösung anwenden"
                  : `Lösung ${selectedIndex + 1} anwenden`}
              </button>
              <TapirButton
                variant="outline-light"
                className="w-100 mt-2 justify-content-center"
                size="sm"
                icon="close"
                text="Vorschau verwerfen"
                onClick={closePreview}
                disabled={applying || loadingIndex !== null}
              />
            </>
          )}
        </div>
      )}

      {previewResponse?.totalSolutions === 0 && (
        <small className="text-warning d-block mt-1">
          Keine Lösung gefunden.
        </small>
      )}

      {error && (
        <div
          className="alert alert-danger py-1 px-2 mt-2 mb-0"
          style={{ fontSize: "0.8rem" }}
        >
          <XCircleFill className="me-1" />
          <span style={{ whiteSpace: "pre-line" }}>{error}</span>
        </div>
      )}

      <DiagnosticsList diagnostics={diagnostics} />
    </div>
  );
};
