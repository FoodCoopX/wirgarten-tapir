import type { Dispatch, SetStateAction } from "react";
import { useState } from "react";

import { ResponseError } from "../../api-client";
import type { BiddingRoundsApi } from "../../api-client/apis/BiddingRoundsApi.ts";
import type { ResetResult } from "../../api-client/models/ResetResult.ts";
import type { ToastData } from "../../types/ToastData.ts";
import { handleRequestError } from "../../utils/handleRequestError.ts";
import { interpolate } from "../../utils/interpolate.ts";
import type { ResetTarget } from "../types.ts";

interface ResetErrorBody {
  error?: string;
}

interface UseResetMembersArgs {
  api: BiddingRoundsApi;
  roundId: string;
  reload: () => void;
  setResultMessage: (message: string | null) => void;
  setToastDatas: Dispatch<SetStateAction<ToastData[]>>;
}

export function useResetMembers({
  api,
  roundId,
  reload,
  setResultMessage,
  setToastDatas,
}: UseResetMembersArgs) {
  const [target, setTarget] = useState<ResetTarget | null>(null);
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [confirmStep, setConfirmStep] = useState(false);

  const openResetModal = (
    memberIds: string[] | null,
    memberNames: string[],
  ) => {
    setTarget({ memberIds, memberNames });
    setReason("");
    setError(null);
    setConfirmStep(false);
  };

  const closeResetModal = () => {
    if (!loading) {
      setTarget(null);
      setConfirmStep(false);
    }
  };

  const nextStep = () => {
    if (!target) {
      return;
    }
    if (!reason.trim()) {
      setError("Bitte eine Begründung für die Zurücksetzung angeben.");
      return;
    }
    setError(null);
    setConfirmStep(true);
  };

  const backStep = () => {
    setConfirmStep(false);
    setError(null);
  };

  const readErrorBody = async (
    requestError: unknown,
  ): Promise<ResetErrorBody | null> => {
    if (requestError instanceof ResponseError) {
      return (await requestError.response
        .clone()
        .json()
        .catch(() => null)) as ResetErrorBody | null;
    }
    return null;
  };

  const runReset = async () => {
    if (!target) {
      return;
    }
    if (!reason.trim()) {
      setError("Bitte eine Begründung für die Zurücksetzung angeben.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const response = await api.biddingRoundsApiResetMembersCreate({
        roundId,
        resetMemberRequest: {
          all: target.memberIds === null,
          memberIds: target.memberIds ?? undefined,
          reason,
        },
      });
      const results: ResetResult[] = response.results ?? [];
      const resetted = results.filter((result) => result.state === "resetted");
      setResultMessage(
        interpolate(
          "Zurückgesetzt: {members} Mitglied(er), {subscriptions} Verträge gelöscht, {contributions} Solidaritätsbeiträge zurückgesetzt.",
          {
            members: resetted.length,
            subscriptions: resetted.reduce(
              (sum, result) => sum + result.subscriptionsDeleted,
              0,
            ),
            contributions: resetted.reduce(
              (sum, result) => sum + (result.contributionReverted ? 1 : 0),
              0,
            ),
          },
        ),
      );
      setTarget(null);
      setConfirmStep(false);
      reload();
    } catch (requestError) {
      const body = await readErrorBody(requestError);
      if (body?.error) {
        setError(body.error);
      } else {
        handleRequestError(
          requestError,
          "Die Mitglieder konnten nicht zurückgesetzt werden.",
          setToastDatas,
        );
      }
    } finally {
      setLoading(false);
    }
  };

  return {
    target,
    reason,
    setReason,
    error,
    loading,
    confirmStep,
    openResetModal,
    closeResetModal,
    nextStep,
    backStep,
    runReset,
  };
}
