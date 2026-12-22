import React, { useEffect, useRef, useState } from "react";
import { ListGroup, Spinner } from "react-bootstrap";
import {
  BestellWizardApi,
  type BestellWizardApiOrderFeedbacksListSourceEnum,
  type OrderFeedback,
} from "../api-client";
import TapirButton from "../components/TapirButton.tsx";
import TapirToastContainer from "../components/TapirToastContainer.tsx";
import { useApi } from "../hooks/useApi.ts";
import { ToastData } from "../types/ToastData.ts";
import { formatDateNumeric } from "../utils/formatDateNumeric.ts";
import { handleRequestError } from "../utils/handleRequestError.ts";

const PAGE_SIZE = 10;

interface OrderFeedbackListProps {
  source: BestellWizardApiOrderFeedbacksListSourceEnum;
}

const OrderFeedbackList: React.FC<OrderFeedbackListProps> = ({ source }) => {
  const api = useApi(BestellWizardApi);
  const listTopRef = useRef<HTMLDivElement>(null);
  const [feedbacks, setFeedbacks] = useState<OrderFeedback[]>([]);
  const [totalCount, setTotalCount] = useState<number>();
  const [limit, setLimit] = useState(PAGE_SIZE);
  const [loading, setLoading] = useState(true);
  const [toastDatas, setToastDatas] = useState<ToastData[]>([]);

  useEffect(() => {
    setLoading(true);
    api
      .bestellWizardApiOrderFeedbacksList({ limit, source })
      .then((page) => {
        setFeedbacks(page.results);
        setTotalCount(page.count);
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Feedbacks",
          setToastDatas,
        ),
      )
      .finally(() => setLoading(false));
  }, [limit, source]);

  function showOnlyNewest() {
    setLimit(PAGE_SIZE);
    listTopRef.current?.scrollIntoView();
  }

  function getCountText(total: number) {
    if (total === 0) return "Noch kein Feedback";
    if (total > feedbacks.length) {
      return `Die neuesten ${feedbacks.length} von ${total}`;
    }
    return total === 1 ? "1 Feedback" : `Alle ${total} Feedbacks`;
  }

  function getShowOlderText(numberOfHiddenFeedbacks: number) {
    return numberOfHiddenFeedbacks === 1
      ? "1 älteres Feedback anzeigen"
      : `${Math.min(PAGE_SIZE, numberOfHiddenFeedbacks)} ältere Feedbacks anzeigen`;
  }

  const numberOfHiddenFeedbacks = (totalCount ?? 0) - feedbacks.length;

  return (
    <div ref={listTopRef} style={{ scrollMarginTop: "8rem" }}>
      {totalCount === undefined ? (
        loading && <Spinner />
      ) : (
        <>
          <p className={"text-center text-muted"} aria-live={"polite"}>
            {getCountText(totalCount)}
          </p>
          <ListGroup variant={"flush"}>
            {feedbacks.map((feedback) => (
              <ListGroup.Item key={feedback.id} className={"px-0"}>
                <div className={"d-flex justify-content-between gap-3"}>
                  {feedback.memberUrl ? (
                    <a href={feedback.memberUrl}>
                      <strong>
                        {feedback.firstName} {feedback.lastName}
                      </strong>
                    </a>
                  ) : (
                    <span>
                      <strong>
                        {feedback.firstName} {feedback.lastName}
                      </strong>{" "}
                      <small className={"text-muted"}>
                        (Wartelisten-Eintrag)
                      </small>
                    </span>
                  )}
                  <small className={"text-muted text-nowrap"}>
                    {formatDateNumeric(feedback.createdAt, true)}
                  </small>
                </div>
                <small className={"text-muted"}>
                  {[feedback.email, feedback.phoneNumber]
                    .filter(Boolean)
                    .join(" | ")}
                </small>
                <p className={"mb-0 mt-1 text-break"}>
                  {feedback.feedbackText}
                </p>
              </ListGroup.Item>
            ))}
          </ListGroup>
          <div className={"d-flex flex-wrap justify-content-center gap-2 mt-3"}>
            {numberOfHiddenFeedbacks > 0 && (
              <TapirButton
                variant={"outline-secondary"}
                icon={"expand_more"}
                size={"sm"}
                text={getShowOlderText(numberOfHiddenFeedbacks)}
                loading={loading}
                onClick={() => setLimit(feedbacks.length + PAGE_SIZE)}
              />
            )}
            {feedbacks.length > PAGE_SIZE && (
              <TapirButton
                variant={"outline-secondary"}
                icon={"expand_less"}
                size={"sm"}
                text={`Nur die letzten ${PAGE_SIZE} anzeigen`}
                disabled={loading}
                onClick={showOnlyNewest}
              />
            )}
          </div>
        </>
      )}
      <TapirToastContainer
        toastDatas={toastDatas}
        setToastDatas={setToastDatas}
      />
    </div>
  );
};

export default OrderFeedbackList;
