import React from "react";
import { Badge, Form, OverlayTrigger, Tooltip } from "react-bootstrap";
import { DayOfWeekEnum } from "../api-client";
import TapirButton from "../components/TapirButton.tsx";
import PickingDeliveryDayHints from "./PickingDeliveryDayHints.tsx";
import {
  getPickingOpeningTime,
  OpeningTimeRow,
  WEEKDAYS,
} from "./pickupLocationForm.ts";

function buildFollowingOpeningTime(
  openingTime: OpeningTimeRow | undefined,
): OpeningTimeRow {
  if (openingTime === undefined) {
    return { dayOfWeek: 0, openTime: "", closeTime: "" };
  }
  return {
    ...openingTime,
    dayOfWeek: ((openingTime.dayOfWeek + 1) % 7) as DayOfWeekEnum,
  };
}

interface OpeningTimesEditorProps {
  openingTimes: OpeningTimeRow[];
  onChange: (openingTimes: OpeningTimeRow[]) => void;
  error?: string;
  pickingEnabled: boolean;
}

const OpeningTimesEditor: React.FC<OpeningTimesEditorProps> = ({
  openingTimes,
  onChange,
  error,
  pickingEnabled,
}) => {
  const pickingOpeningTime = getPickingOpeningTime(openingTimes);

  function updateOpeningTime(index: number, changes: Partial<OpeningTimeRow>) {
    onChange(
      openingTimes.map((openingTime, currentIndex) =>
        currentIndex === index ? { ...openingTime, ...changes } : openingTime,
      ),
    );
  }

  function duplicateOpeningTime(index: number) {
    onChange([
      ...openingTimes.slice(0, index + 1),
      buildFollowingOpeningTime(openingTimes[index]),
      ...openingTimes.slice(index + 1),
    ]);
  }

  function removeOpeningTime(index: number) {
    onChange(openingTimes.filter((_, currentIndex) => currentIndex !== index));
  }

  return (
    <>
      {pickingEnabled && (
        <Form.Text as={"div"} className={"d-flex gap-1 mt-0 mb-2"}>
          <span
            className={"material-icons"}
            style={{ fontSize: "1rem", flexShrink: 0, lineHeight: "inherit" }}
          >
            info
          </span>
          <span>
            Kommissionierung: Als Liefertag dieses Abholorts zählt der erste
            Abholtag der Woche (Montag bis Sonntag). Gibt es an diesem Tag
            mehrere Abholzeiten, wird die früheste übernommen.
          </span>
        </Form.Text>
      )}
      {openingTimes.map((openingTime, index) => (
        <div className={"d-flex gap-2 mb-2 align-items-center"} key={index}>
          <Form.Select
            value={openingTime.dayOfWeek}
            onChange={(event) =>
              updateOpeningTime(index, {
                dayOfWeek: Number(event.target.value) as DayOfWeekEnum,
              })
            }
          >
            {WEEKDAYS.map((weekday, dayOfWeek) => (
              <option key={dayOfWeek} value={dayOfWeek}>
                {weekday}
              </option>
            ))}
          </Form.Select>
          <Form.Control
            type={"time"}
            required={true}
            value={openingTime.openTime}
            onChange={(event) =>
              updateOpeningTime(index, { openTime: event.target.value })
            }
          />
          <span>–</span>
          <Form.Control
            type={"time"}
            required={true}
            value={openingTime.closeTime}
            onChange={(event) =>
              updateOpeningTime(index, { closeTime: event.target.value })
            }
          />
          {pickingEnabled && (
            <div style={{ minWidth: "4.5em" }}>
              {openingTime === pickingOpeningTime && (
                <OverlayTrigger
                  placement={"top"}
                  overlay={
                    <Tooltip>
                      Dieser Tag und diese Uhrzeit werden in die
                      Kommissionierung übernommen.
                    </Tooltip>
                  }
                >
                  <Badge bg={"primary"}>Liefertag</Badge>
                </OverlayTrigger>
              )}
            </div>
          )}
          <TapirButton
            variant={"outline-secondary"}
            icon={"content_copy"}
            size={"sm"}
            tooltip={"Für den nächsten Tag kopieren"}
            onClick={() => duplicateOpeningTime(index)}
          />
          <TapirButton
            variant={"outline-danger"}
            icon={"delete"}
            size={"sm"}
            onClick={() => removeOpeningTime(index)}
          />
        </div>
      ))}
      {error && (
        <div className={"invalid-message text-danger small mb-2"}>{error}</div>
      )}
      <TapirButton
        variant={"outline-primary"}
        icon={"add"}
        size={"sm"}
        text={"Abholzeit hinzufügen"}
        onClick={() =>
          onChange([
            ...openingTimes,
            buildFollowingOpeningTime(openingTimes.at(-1)),
          ])
        }
      />
      {pickingEnabled && pickingOpeningTime && (
        <PickingDeliveryDayHints
          openingTimes={openingTimes}
          pickingOpeningTime={pickingOpeningTime}
        />
      )}
    </>
  );
};

export default OpeningTimesEditor;
