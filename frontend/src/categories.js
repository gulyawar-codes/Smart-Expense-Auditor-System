export const REIMBURSEMENT_CATEGORIES = [
  { value: "CAB_FUEL", label: "Cab or fuel Reimbursement" },
  { value: "FOOD", label: "Food Reimbursement" },
  { value: "CLIENT_MEAL", label: "Client Lunch/Dinner" },
  { value: "TRAINING", label: "Certification & Training Reimbursement" },
  { value: "BUSINESS", label: "Business Reimbursement" },
  { value: "MISC", label: "Miscellaneous Reimbursement" },
];

export function categoryLabel(value) {
  const match = REIMBURSEMENT_CATEGORIES.find((item) => item.value === value);
  return match ? match.label : value || "";
}
