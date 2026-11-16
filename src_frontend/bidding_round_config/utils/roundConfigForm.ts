import { BiddingProcedureEnum } from "../../api-client/models/BiddingProcedureEnum.ts";
import { PatchedRoundConfigRequest } from "../../api-client/models/PatchedRoundConfigRequest.ts";
import { Round } from "../../api-client/models/Round.ts";
import { RoundCreateRequest } from "../../api-client/models/RoundCreateRequest.ts";
import { RoundProductPriceInputRequest } from "../../api-client/models/RoundProductPriceInputRequest.ts";
import { RoundFormState } from "../types.ts";

export function toInputValue(date: Date | null): string {
  if (!date) {
    return "";
  }
  const local = new Date(date);
  local.setMinutes(local.getMinutes() - local.getTimezoneOffset());
  return local.toISOString().slice(0, 16);
}

export function roundToForm(round: Round): RoundFormState {
  const prices: RoundFormState["prices"] = {};
  for (const price of round.product?.prices ?? []) {
    prices[price.productId] = {
      referenceValue: price.referenceValue ?? "",
      minAmount: price.minAmount ?? "",
      size: price.size ?? "",
    };
  }
  return {
    name: round.name,
    growingPeriodId: round.growingPeriodId ?? "",
    startAt: toInputValue(round.startAt),
    endAt: toInputValue(round.endAt),
    comment: round.comment,
    productTypeId: round.product?.productTypeId ?? "",
    targetAmountPerYear: round.product?.targetAmountPerYear ?? "",
    biddingProcedure: round.biddingProcedure,
    bidLevels: String(round.bidLevels),
    includeAutoRenewed: round.includeAutoRenewed,
    prices,
  };
}

export function buildPrices(
  form: RoundFormState,
): RoundProductPriceInputRequest[] {
  return Object.entries(form.prices).map(([productId, price]) => ({
    productId,
    referenceValue: price.referenceValue || null,
    minAmount: price.minAmount || null,
    size: price.size,
  }));
}

export function buildCreateRequest(form: RoundFormState): RoundCreateRequest {
  return {
    growingPeriodId: form.growingPeriodId,
    name: form.name,
    startAt: form.startAt ? new Date(form.startAt) : null,
    endAt: new Date(form.endAt),
    comment: form.comment,
    productTypeId: form.productTypeId || null,
    targetAmountPerYear: form.targetAmountPerYear || null,
    biddingProcedure: form.biddingProcedure as BiddingProcedureEnum,
    bidLevels:
      form.biddingProcedure === "bid_range" ? 2 : Number(form.bidLevels) || 1,
    includeAutoRenewed: form.includeAutoRenewed,
    prices: buildPrices(form),
  };
}

export function buildUpdateRequest(
  form: RoundFormState,
): PatchedRoundConfigRequest {
  return {
    name: form.name,
    comment: form.comment,
    startAt: new Date(form.startAt),
    endAt: new Date(form.endAt),
    productTypeId: form.productTypeId,
    targetAmountPerYear: form.targetAmountPerYear || null,
    biddingProcedure: form.biddingProcedure as BiddingProcedureEnum,
    bidLevels:
      form.biddingProcedure === "bid_range" ? 2 : Number(form.bidLevels) || 1,
    includeAutoRenewed: form.includeAutoRenewed,
    prices: buildPrices(form),
  };
}
