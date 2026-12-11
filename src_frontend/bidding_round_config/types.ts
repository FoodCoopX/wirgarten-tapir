export interface PriceDraft {
  referenceValue: string;
  minAmount: string;
  size: string;
}

export interface RoundFormState {
  name: string;
  growingPeriodId: string;
  startAt: string;
  endAt: string;
  productTypeId: string;
  targetAmountPerYear: string;
  biddingProcedure: string;
  bidLevels: string;
  updateExistingContracts: boolean;
  prices: Record<string, PriceDraft>;
}

export const EMPTY_FORM: RoundFormState = {
  name: "",
  growingPeriodId: "",
  startAt: "",
  endAt: "",
  productTypeId: "",
  targetAmountPerYear: "",
  biddingProcedure: "simple",
  bidLevels: "1",
  updateExistingContracts: false,
  prices: {},
};
