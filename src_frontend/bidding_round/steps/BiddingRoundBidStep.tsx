import React, { useRef } from "react";
import { Carousel, Form } from "react-bootstrap";
import { CarouselRef } from "react-bootstrap/Carousel";

import {
  BiddableProduct,
  CurrentPickupLocation,
  RoundTexts,
} from "../../api-client";
import NextStepButton from "../../components/mobile_wizard/NextStepButton.tsx";
import { BUTTON_VARIANT } from "../../components/mobile_wizard/utils/BUTTON_VARIANT.ts";
import TapirButton from "../../components/TapirButton.tsx";
import TapirHelpButton from "../../components/TapirHelpButton.tsx";
import { formatCurrency } from "../../utils/formatCurrency.ts";
import PickupLocationRow from "../components/PickupLocationRow.tsx";
import {
  getMonthlyTotal,
  getYearlyAmount,
  parseEuroAmount,
  sanitizeEuroAmountInput,
} from "../utils/amounts.ts";
import {
  getAmountLevelLabels,
  getBidRangeLabels,
} from "../utils/getLevelLabels.ts";
import {
  MINIMUM_CONTRIBUTION_HELP_TEXT,
  REFERENCE_VALUE_HELP_TEXT,
} from "../utils/statusHelpTexts.ts";

interface BiddingRoundBidStepProps {
  biddableProduct: BiddableProduct;
  texts: RoundTexts;
  isBidRange: boolean;
  requiredAmountLevels: number;
  selectedVariantId: string | null;
  onSelectVariant: (variantId: string) => void;
  quantity: number;
  onQuantityChange: (quantity: number) => void;
  amounts: string[];
  onAmountChange: (levelIndex: number, value: string) => void;
  currentPickupLocation: CurrentPickupLocation | null;
  sharesEnabled: boolean;
  carouselEnabled: boolean;
  goToNextStep: () => void;
  stepActive: boolean;
}

const MIN_QUANTITY = 1;
const MAX_QUANTITY = 5;

const BiddingRoundBidStep: React.FC<BiddingRoundBidStepProps> = ({
  biddableProduct,
  texts,
  isBidRange,
  requiredAmountLevels,
  selectedVariantId,
  onSelectVariant,
  quantity,
  onQuantityChange,
  amounts,
  onAmountChange,
  currentPickupLocation,
  sharesEnabled,
  carouselEnabled,
  goToNextStep,
  stepActive,
}) => {
  const selectedVariant = biddableProduct.products.find(
    (variant) => variant.id === selectedVariantId,
  );
  const selectedIndex = Math.max(
    0,
    biddableProduct.products.findIndex(
      (variant) => variant.id === selectedVariantId,
    ),
  );
  const carouselRef = useRef<CarouselRef>(null);

  const renderVariant = (
    variant: (typeof biddableProduct.products)[number],
  ) => (
    <div className={"d-flex flex-column align-items-center"}>
      <div
        className={"d-flex flex-row align-items-center justify-content-center"}
        style={{ width: "100%" }}
      >
        {variant.imageUrl ? (
          <img
            src={variant.imageUrl}
            style={{
              maxWidth: "40dvw",
              maxHeight: "30dvh",
              objectFit: "contain",
            }}
            alt={"Photo von " + variant.name}
          />
        ) : (
          <div style={{ height: "10dvh" }} />
        )}
      </div>
      <div className={"d-flex flex-row gap-2 justify-content-center"}>
        <strong>{variant.name}</strong>
      </div>
    </div>
  );

  const selectedReferenceValue = selectedVariant?.referenceValue
    ? Number(selectedVariant.referenceValue) * Number(selectedVariant.size ?? 1)
    : null;

  function buildImageAtIndex(index: number, isBeforeButton: boolean) {
    const variant = biddableProduct.products[index];
    if (!variant) {
      return null;
    }

    return (
      <div
        style={{
          position: "absolute",
          left: isBeforeButton ? "2dvw" : undefined,
          right: isBeforeButton ? undefined : "2dvw",
          top: "47%",
          transform: "translate(0, -50%)",
          cursor: "pointer",
          zIndex: 10,
        }}
        className={"d-flex flex-column align-items-center"}
      >
        <TapirButton
          variant="outline-secondary"
          size="sm"
          style={{ padding: 0 }}
          onClick={() =>
            isBeforeButton
              ? carouselRef.current?.prev()
              : carouselRef.current?.next()
          }
          text={
            <span className={"d-flex flex-column align-items-center"}>
              <span className={"material-icons"}>
                {isBeforeButton ? "chevron_left" : "chevron_right"}
              </span>
              {variant.imageUrl && (
                <img
                  src={variant.imageUrl}
                  style={{
                    maxWidth: "8dvh",
                    objectFit: "contain",
                  }}
                  alt={"Photo von " + variant.name}
                />
              )}
            </span>
          }
        />
      </div>
    );
  }

  const levelLabels = isBidRange
    ? getBidRangeLabels(texts)
    : getAmountLevelLabels(texts, requiredAmountLevels);

  const size = Number(selectedVariant?.size ?? 1);
  const minAmountPerSize = Number(selectedVariant?.minAmount ?? 0);
  const minAmountPerShare = size > 0 ? minAmountPerSize / size : 0;
  const minTotal = minAmountPerShare * quantity;

  return (
    <>
      <div className={"d-flex flex-column gap-2 w-100"}>
        {carouselEnabled ? (
          biddableProduct.products.length > 1 ? (
            <Carousel
              activeIndex={selectedIndex}
              onSelect={(index) =>
                onSelectVariant(biddableProduct.products[index].id)
              }
              controls={false}
              indicators={false}
              interval={null}
              touch={true}
              variant={"dark"}
              ref={carouselRef}
              wrap={false}
              style={{ width: "100%" }}
            >
              {biddableProduct.products.map((variant, index) => (
                <Carousel.Item key={variant.id}>
                  <div
                    className={
                      "d-flex flex-row align-items-center justify-content-center"
                    }
                  >
                    {buildImageAtIndex(index - 1, true)}
                    {renderVariant(variant)}
                    {buildImageAtIndex(index + 1, false)}
                  </div>
                </Carousel.Item>
              ))}
            </Carousel>
          ) : (
            biddableProduct.products.map((variant) => (
              <React.Fragment key={variant.id}>
                {renderVariant(variant)}
              </React.Fragment>
            ))
          )
        ) : (
          selectedVariant && renderVariant(selectedVariant)
        )}

        {sharesEnabled && (
          <Form.Group>
            <Form.Label>
              <strong>Anteile</strong>
            </Form.Label>
            <div
              className={
                "d-flex flex-row gap-2 align-items-center justify-content-center"
              }
            >
              <TapirButton
                variant={BUTTON_VARIANT}
                icon={"remove"}
                size={"sm"}
                onClick={() =>
                  onQuantityChange(Math.max(MIN_QUANTITY, quantity - 1))
                }
                disabled={quantity <= MIN_QUANTITY}
              />
              <span className={"fw-bold"}>{quantity}</span>
              <TapirButton
                variant={BUTTON_VARIANT}
                icon={"add"}
                size={"sm"}
                onClick={() =>
                  onQuantityChange(Math.min(MAX_QUANTITY, quantity + 1))
                }
                disabled={quantity >= MAX_QUANTITY}
              />
            </div>
          </Form.Group>
        )}

        <PickupLocationRow
          currentPickupLocation={currentPickupLocation}
          texts={texts}
          variant={"stacked"}
        />

        {isBidRange && texts.bid.bidRangeExplanation && (
          <p
            className={"text-muted mb-0"}
            dangerouslySetInnerHTML={{
              __html: texts.bid.bidRangeExplanation,
            }}
          />
        )}

        {Array.from({ length: requiredAmountLevels }, (_, levelIndex) => {
          const parsedAmount = parseEuroAmount(amounts[levelIndex]);
          const yearlyAmount =
            parsedAmount === null
              ? null
              : getYearlyAmount(parsedAmount, quantity);
          return (
            <div key={levelLabels[levelIndex] ?? levelIndex}>
              <Form.Group>
                <Form.Label>
                  <strong>{levelLabels[levelIndex]}</strong>
                </Form.Label>
                <Form.Control
                  type={"text"}
                  inputMode={"decimal"}
                  placeholder={"0,00"}
                  value={amounts[levelIndex]}
                  onChange={(event) =>
                    onAmountChange(
                      levelIndex,
                      sanitizeEuroAmountInput(event.target.value),
                    )
                  }
                />
              </Form.Group>
              <p className={"text-center mb-0 small"}>
                {texts.bid.liveYearlyLabel}{" "}
                <strong>
                  {yearlyAmount === null ? "–" : formatCurrency(yearlyAmount)}
                </strong>
              </p>
              {quantity > 1 && parsedAmount !== null && (
                <p className={"text-center mb-0 small text-muted"}>
                  Beitrag gesamt:{" "}
                  <strong>
                    {formatCurrency(getMonthlyTotal(parsedAmount, quantity))}{" "}
                    {texts.bid.monthlyUnit}
                  </strong>
                </p>
              )}
            </div>
          );
        })}

        {selectedVariant && (
          <div className="small text-muted">
            <span className="d-inline-flex align-items-center gap-1">
              <strong className="text-body">
                {texts.bid.referenceValueLabel || "Richtwert"}
              </strong>
              <TapirHelpButton
                buttonSize={"sm"}
                title={"Richtwert"}
                text={REFERENCE_VALUE_HELP_TEXT}
              />
            </span>{" "}
            {selectedReferenceValue !== null
              ? formatCurrency(selectedReferenceValue)
              : "–"}{" "}
            / Anteil
            <span className="mx-2">·</span>
            <span className="d-inline-flex align-items-center gap-1">
              <strong className="text-body">Mindestbeitrag</strong>
              <TapirHelpButton
                buttonSize={"sm"}
                title={"Mindestbeitrag"}
                text={MINIMUM_CONTRIBUTION_HELP_TEXT}
              />
            </span>{" "}
            {minAmountPerSize > 0 ? formatCurrency(minAmountPerSize) : "–"} /
            Monat
            {minAmountPerSize > 0 && (
              <>
                {" ("}
                {formatCurrency(minAmountPerShare)} / Anteil
                {quantity > 1 &&
                  ` · mind. ${formatCurrency(minTotal)} für ${quantity} Anteile`}
                {")"}
              </>}
            )}
          </div>
        )}
        <div className="small text-muted">
          {[texts.bid.referenceValueHint, texts.bid.minAmountHint]
            .filter(Boolean)
            .join(" · ")}
        </div>
        <div className="small text-muted">
          {[texts.bid.monthlyHint, texts.priceNote].filter(Boolean).join(" ")}
        </div>
      </div>

      <NextStepButton onClick={goToNextStep} stepActive={stepActive} />
    </>
  );
};

export default BiddingRoundBidStep;
