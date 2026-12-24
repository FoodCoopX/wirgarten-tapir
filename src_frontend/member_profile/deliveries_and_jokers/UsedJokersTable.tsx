import dayjs from "dayjs";
import "dayjs/locale/de";
import isSameOrAfter from "dayjs/plugin/isSameOrAfter";
import React from "react";
import { Button, OverlayTrigger, Table, Tooltip } from "react-bootstrap";
import { Joker, JokerWithCancellationLimit } from "../../api-client";
import PlaceholderTableRows from "../../components/PlaceholderTableRows.tsx";
import TapirButton from "../../components/TapirButton.tsx";
import { JokerWording } from "../../types/JokerWording.ts";
import { formatDateText } from "../../utils/formatDateText.ts";
import { getWeekdayDisplay } from "../../utils/getWeekdayDisplay.ts";

interface UsedJokersTableProps {
  jokers: JokerWithCancellationLimit[];
  cancelJoker: (joker: Joker) => void;
  requestLoading: boolean;
  selectedJokerForCancellation: Joker | undefined;
  weekdayLimit: number;
  deliveriesLoading: boolean;
  jokerWording: JokerWording;
}

const UsedJokersTable: React.FC<UsedJokersTableProps> = ({
  jokers,
  requestLoading,
  cancelJoker,
  selectedJokerForCancellation,
  weekdayLimit,
  deliveriesLoading,
  jokerWording,
}) => {
  dayjs.extend(isSameOrAfter);

  return (
    <Table striped hover responsive size={"sm"}>
      <thead>
        <tr>
          <th>Lieferdatum</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        {deliveriesLoading ? (
          <PlaceholderTableRows nbRows={4} nbColumns={2} size={"sm"} />
        ) : (
          <>
            {jokers.map((jokerWithCancellation) => (
              <tr key={jokerWithCancellation.joker.id}>
                <td>
                  {formatDateText(jokerWithCancellation.deliveryDate)}
                  <br />
                  <small>
                    KW{dayjs(jokerWithCancellation.deliveryDate).week()}
                  </small>
                </td>
                <td className={"text-wrap"}>
                  {dayjs(jokerWithCancellation.cancellationLimit).isSameOrAfter(
                    new Date(),
                    "day",
                  ) ? (
                    <TapirButton
                      text={`${jokerWording.singular} absagen`}
                      variant={"outline-primary"}
                      size={"sm"}
                      icon={"cancel"}
                      onClick={() => cancelJoker(jokerWithCancellation.joker)}
                      disabled={requestLoading}
                      loading={
                        jokerWithCancellation.joker ==
                        selectedJokerForCancellation
                      }
                    />
                  ) : (
                    <OverlayTrigger
                      overlay={
                        <Tooltip
                          id={"tooltip-" + jokerWithCancellation.joker.id}
                        >
                          Absagen ist nur bis {getWeekdayDisplay(weekdayLimit)},
                          23:59 Uhr vor dem Liefertag möglich.
                        </Tooltip>
                      }
                    >
                      <Button size={"sm"} variant={"outline-secondary"}>
                        <span
                          className={"material-icons"}
                          style={{ fontSize: "16px" }}
                        >
                          info
                        </span>
                      </Button>
                    </OverlayTrigger>
                  )}
                </td>
              </tr>
            ))}
          </>
        )}
      </tbody>
    </Table>
  );
};

export default UsedJokersTable;
