import React, { useState } from "react";
import { Card } from "react-bootstrap";
import { SubscriptionManagementExtraPart } from "../api-client";
import TapirButton from "../components/TapirButton.tsx";
import MailCategoryCheckboxes from "../member_profile/mail_category/MailCategoryCheckboxes.tsx";

interface SubscriptionManagementMailCategoriesCardProps {
  extra: SubscriptionManagementExtraPart;
  saving: boolean;
  onSave: (categoriesRegisteredTo: { [key: string]: boolean }) => void;
}

const SubscriptionManagementMailCategoriesCard: React.FC<
  SubscriptionManagementMailCategoriesCardProps
> = ({ extra, saving, onSave }) => {
  const [categoriesRegisteredTo, setCategoriesRegisteredTo] = useState(
    extra.categoriesRegisteredTo,
  );

  return (
    <Card>
      <Card.Header>
        <h5 className={"mb-0"}>Mail-Kategorien</h5>
      </Card.Header>
      <Card.Body>
        <MailCategoryCheckboxes
          categories={extra.categories}
          categoriesRegisteredTo={categoriesRegisteredTo}
          setCategoriesRegisteredTo={setCategoriesRegisteredTo}
          alwaysOnIsLocked={false}
        />
      </Card.Body>
      <Card.Footer>
        <span className={"d-flex flex-wrap justify-content-end gap-2"}>
          <TapirButton
            variant={"primary"}
            icon={"save"}
            text={"Speichern"}
            onClick={() => onSave(categoriesRegisteredTo)}
            loading={saving}
          />
        </span>
      </Card.Footer>
    </Card>
  );
};

export default SubscriptionManagementMailCategoriesCard;
