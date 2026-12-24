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
import { useApi } from "../../../hooks/useApi";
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
  onPreviewDetail?: (detail: SolverPreviewDetailResponse) => void;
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
            <span>{d.message}</span>
          </div>
        ))}
      </div>
    </div>
  );
};

const describeSolution = (solution: SolverPreviewSolutionSummary): string => {
  const parts = [
    `${solution.totalBaked} Brote`,
    `${solution.sessionsUsed} ${solution.sessionsUsed === 1 ? "Ofengang" : "Ofengänge"}`,
  ];
  if (solution.membersWithPreferences > 0) {
    parts.push(
      `${solution.membersSatisfied} von ${solution.membersWithPreferences} Lieblingsbrot-Wünschen erfüllt`,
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

  // The plan on screen, which is the one that gets applied.
  const selectedIndex = detail?.solutionIndex ?? null;
  const selectedSolution =
    selectedIndex === null
      ? undefined
      : previewResponse?.solutions[selectedIndex];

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

  const handleRunPreview = () => {
    setRunning(true);
    setError(null);
    setDiagnostics([]);
    setPreviewResponse(null);
    setDetail(null);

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
          loadDetail(0);
        }
      })
      .catch((error) => showSolverError(error, "Solver fehlgeschlagen"))
      .finally(() => {
        setRunning(false);
      });
  };

  const loadDetail = (index: number) => {
    setLoadingIndex(index);
    setError(null);
    bakeryApi
      .bakeryApiBakerySolverPreviewDetailRetrieve({
        year,
        deliveryWeek,
        deliveryDay,
        solutionIndex: index,
      })
      .then((detailResponse) => {
        if (!isMountedRef.current) return;
        setDetail(detailResponse);
        onPreviewDetail?.(detailResponse);
      })
      .catch((error) =>
        showSolverError(error, `Fehler beim Laden von Lösung ${index + 1}`),
      )
      .finally(() => {
        setLoadingIndex(null);
      });
  };

  const handleApply = () => {
    if (selectedIndex === null) return;
    setApplying(true);
    setError(null);
    bakeryApi
      .bakeryApiBakerySolverApplyCreate({
        solverApplyRequestRequest: {
          year,
          deliveryWeek,
          deliveryDay,
          solutionIndex: selectedIndex,
        },
      })
      .then(() => {
        if (isMountedRef.current) onApplied?.();
      })
      .catch((error) => showSolverError(error, "Anwenden fehlgeschlagen"))
      .finally(() => {
        setApplying(false);
      });
  };

  return (
    <div className="mt-2">
      <button
        className="btn btn-sm btn-light w-100"
        onClick={handleRunPreview}
        disabled={running}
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
            {previewResponse.solutions.map((sol, i) => (
              <button
                key={i}
                className={`btn btn-sm ${i === selectedIndex ? "btn-light" : "btn-outline-light"}`}
                style={{
                  minWidth: "32px",
                  padding: "2px 6px",
                  fontSize: "0.75rem",
                }}
                onClick={() => loadDetail(i)}
                disabled={running || applying || loadingIndex !== null}
                title={`Lösung ${i + 1}: ${describeSolution(sol)}`}
              >
                {i + 1}
              </button>
            ))}
          </div>

          {selectedSolution && (
            <small className="text-white d-block mt-1">
              {describeSolution(selectedSolution)}
            </small>
          )}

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
          {error}
        </div>
      )}

      <DiagnosticsList diagnostics={diagnostics} />
    </div>
  );
};
