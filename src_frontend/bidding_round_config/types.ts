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
  comment: string;
  productTypeId: string;
  targetAmountPerYear: string;
  prices: Record<string, PriceDraft>;
}

export const EMPTY_FORM: RoundFormState = {
  name: "",
  growingPeriodId: "",
  startAt: "",
  endAt: "",
  comment: "",
  productTypeId: "",
  targetAmountPerYear: "",
  prices: {},
};
